#!/usr/bin/env python3
"""Prepare isolated Voice Lab projects for the optional Tyranny narrator.

Source extraction is projected onto one narrator without changing the source cast, audio,
keepers or queue progress. Refreshing updates the source snapshot while retaining every
optional take, keeper and local text edit. No audio generation or game installation occurs.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "lab"))
import bark_casting
import dupes
import spoken
from narrator_source_manifest import SOURCE_FILES, source_snapshot

VOICE_ID = "local_qfg1-000-narrator"
VOICE_NAME = "Narrator - Rich Warm Elias Thornwell"
GAMES = ("hk", "dragonfall", "dms")

# Reviewed actorless object descriptions in the original Returns extraction. They have
# Unknown speaker labels, but the source text describes an interaction rather than dialogue.
# Exact wording is required so a future attribution change cannot silently expand this review.
REVIEWED_DMS_NARRATION = {
    "bark_0660dd6003af921d": "The old television is tuned to a dead channel.",
    "bark_20535b596b61f6b1": "You take the BTL recording.",
    "bark_2dc5167688158b7e": "The frame around the painting of the lighthouse pops back out",
    "bark_301cbb8a25c8fca4": "The ganger throws a hunk of rotten meat through the bars.",
    "bark_3536c72e1e26eced": "Found a key...",
    "bark_4a2c5b879184fe0f": "The elevator slowly grinds into motion.",
    "bark_5c8dfa255c522c2d": "The frame around the painting of telestrian security pops back out",
    "bark_683b0e79f3d6f751": "The smell of rotting flesh is immense. The remains appear to be from multiple metahumans.",
    "bark_6a7d649c5f802c3a": "There's an unlabeled trivid disc in the second drawer.",
    "bark_76ffd2863b15c7b9": "This weak hearth spirit refuses to leave the apartment...",
    "bark_770908c440c50583": "Compared to the squalor below, Stevie J lives like a king.",
    "bark_855f90780e64dd2d": "The frame around the painting of the clock tower pops back out",
    "bark_9724c41020a3af04": "You find an unlabeled trivid disc. You have no way of playing back the disc at this time.",
    "bark_b5b5f0b3a05d48e8": "The frame around the painting of the harvesters pops back out",
    "bark_cd31fd7548a06cd1": "You hear scratching coming from the crypt.",
    "bark_d6837c9bfbba5ef0": "The frame clicks into place and the painting slides back into the wall",
    "bark_df1c7ccbb6a73009": "You hear scratching coming from a crypt.",
    "bark_fdbfd93df92a49e4": "The frame around the painting of the mountians pops back out",
    **{f"7f0e600a306434041700487e_{n}":
       "Relocate the turret to position:" if n == 0 else "Do you want to place the turret here?"
       for n in range(7)},
}
REVIEWED_DF_NARRATION = {
    "bark_1ec2ae2772e97216": "His uniform is intact and unbloodied. Unfortunately, there's no way that it'll fit you.",
    "bark_55ede4650ee1c901": "Doesn't look like the train will be going anywhere with the access bridge extended.",
    "bark_ed71c34111a30061": "The heavy duty optical cable clicks back into its socket.",
    "bark_ed613b863c242695": "This data tap’s protocol buffer is now reset.",
    "52697f8830303198080038b0_0": "This file cabinet is crammed full of Humanis propaganda.",
}


def load(path, default=None):
    return json.loads(Path(path).read_text()) if Path(path).exists() else copy.deepcopy(default)


def save(path, value, only_missing=False):
    path = Path(path)
    if only_missing and path.exists():
        return
    text = json.dumps(value, ensure_ascii=False, indent=1) + "\n"
    if path.exists() and path.read_text() == text:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(text)
    temporary.replace(path)


def fingerprint(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest() if Path(path).is_file() else None


def base_key(line):
    return spoken.line_key(line, 0)


def build_projection(data, game, voice=None):
    """Pure projection plus runtime bindings, with no dependency on selected source takes."""
    data = Path(data)
    source_fingerprints = source_snapshot(data)
    src = {name: load(data / name, {}) for name in SOURCE_FILES}
    chars, segs = src["characters.json"], src["line_segments.json"]
    edits, directed = src["text_edits.json"], src["directed.json"]
    variants = src["variants.json"].get("segments") or {}
    spoken_ov = src["spoken_overrides.json"]
    prefix = src["directed_prefix.json"].get("narrator") or ""
    voice = voice or {"voiceId": VOICE_ID, "voiceName": VOICE_NAME}
    profile = f"srr-{game}-tyranny-narrator"
    rows, projected_segs, projected_directed, projected_variants = {}, {}, {}, {}
    lines, kinds, slots, whole = {}, {}, {}, []
    bark_speakers = {}
    reviewed = {}
    source_narrator = (src["picks.json"].get("narrator") or {}).get("voiceId")

    def review(key, text):
        expected = {"dms": REVIEWED_DMS_NARRATION, "dragonfall": REVIEWED_DF_NARRATION}.get(game, {}).get(key)
        if expected is None:
            return False
        if text != expected:
            raise ValueError(f"Reviewed narrator source changed: {key}")
        reviewed[key] = {"text": text, "reason": "Reviewed object interaction narration, no character performance."}
        return True

    def remember_text(key, raw):
        ent = variants.get(key) or {}
        if ent.get("v"):
            projected_variants[key] = copy.deepcopy(ent)
            projected_variants[key]["v"] = {
                vid: spoken.variant_effective_text(key, f"{key}#{vid}", value, edits, directed)
                for vid, value in ent["v"].items()
            }
        else:
            projected_directed[key] = spoken.effective_text(key, raw, edits, directed)

    def bind(runtime, sequence, kind, all_slots):
        if runtime in lines and lines[runtime] != sequence:
            raise ValueError(f"Conflicting narrator runtime mapping: {runtime}")
        lines[runtime], kinds[runtime], slots[runtime] = sequence, kind, all_slots
        if all(x is not None for x in sequence) and runtime not in whole:
            whole.append(runtime)

    for character in dupes.cast_of(chars):
        cid = character.get("id")
        for line in character.get("lines") or []:
            if line.get("nonvoiceable") or line.get("testOnly"):
                continue
            key = base_key(line)
            raw = spoken.raw_segments(cid, key, segs, runtime_fallback=True)
            # Match the main Shadowrun builder: standalone narrator lines are single clips.
            plan = ([('narrator', key, spoken.default_spoken(line.get('t') or '', cid, 'gm-tags', spoken_ov.get(key)))]
                    if cid == "narrator" else
                    spoken.segments_for(cid, key, line, segs, "gm-tags", spoken_ov, runtime_fallback=True))
            narrator_slots = []
            for bucket, take_key, text in plan:
                override = src["seg_overrides.json"].get(take_key) or {}
                exact_override = source_narrator and override.get("voiceId") == source_narrator
                exact_review = review(take_key, line.get("t") or "") if not raw else False
                is_narrator = bucket == "narrator" or exact_override or exact_review
                if is_narrator and bucket != "narrator" and raw:
                    raise ValueError(f"Narrator override inside character segments needs an exact key projection: {take_key}")
                if exact_override:
                    reviewed[take_key] = {"text": text, "sourceCharacterId": cid,
                        "reason": "The source per-line voice override explicitly selects the main narrator."}
                narrator_slots.append(is_narrator)
            narrator = [item for item, include in zip(plan, narrator_slots) if include]
            if not narrator:
                continue
            projected = {k: copy.deepcopy(line[k]) for k in ("c", "n", "k", "cn", "y", "runtimeActorId") if k in line}
            projected["t"] = "\n\n".join(t for _, _, t in narrator)
            projected["sourceCharacterId"] = cid
            projected["sourceKind"] = "dialogue"
            if key in rows and rows[key] != projected:
                raise ValueError(f"Narrator source node is owned twice: {key}")
            rows[key] = projected
            if cid != "narrator" and raw:
                projected_segs[key] = [{"who": "gm", "t": t} for _, _, t in narrator]
            for _, take_key, text in narrator:
                remember_text(take_key, text or "")
            variant_ids = sorted({vid for _, take_key, _ in plan for vid in (variants.get(take_key) or {}).get("v", {})})
            for vid in variant_ids or [None]:
                runtime = key + (f"#{vid}" if vid is not None else "")
                sequence, original = [], []
                for (bucket, take_key, _), include in zip(plan, narrator_slots):
                    qualified = take_key + (f"#{vid}" if vid in (variants.get(take_key) or {}).get("v", {}) else "")
                    sequence.append(qualified if include else None)
                    original.append({"bucket": bucket, "key": qualified})
                bind(runtime, sequence, "dialogue", original)

    for key, entry in src["inspect.json"].items():
        if isinstance(entry, dict) and (entry.get("nonvoiceable") or entry.get("testOnly")):
            continue
        raw = entry if isinstance(entry, str) else entry.get("text") or entry.get("spoken") or ""
        if not raw.strip():
            continue
        rows[key] = {"k": key, "c": "Inspect descriptions", "cn": "Inspect descriptions", "t": raw,
                     "sourceKind": "inspect"}
        remember_text(key, raw)
        ent = variants.get(key) or {}
        if ent.get("v"):
            if not ent.get("hashed"):
                raise ValueError(f"Inspect variant does not declare its runtime hash mapping: {key}")
            for vid, text in ent["v"].items():
                runtime = "insp_" + hashlib.md5(text.encode("utf-8")).hexdigest()[:16]
                take_key = f"{key}#{vid}"
                bind(runtime, [take_key], "inspect", [{"bucket": "narrator", "key": take_key}])
        else:
            bind(key, [key], "inspect", [{"bucket": "narrator", "key": key}])

    source_barks = src["barks.json"]
    source_speakers = src["bark_speakers.json"].get("barks") or {}
    casting = bark_casting.BarkCasting(chars, source_barks, source_speakers, src["merges.json"], {})
    flat = lambda text: re.sub(r"\s+", " ", text or "").strip()
    for key, entry in source_barks.items():
        info = source_speakers.get(key) or {}
        reviewed_narrator = review(key, entry.get("text") or "")
        if reviewed_narrator and (entry.get("actorId") or entry.get("sheetId") or
                entry.get("speaker") not in (None, "Unknown", "Narrator", "Narrator (GM)")):
            raise ValueError(f"Reviewed object narration acquired a character actor: {key}")
        if (entry.get("nonverbal") or entry.get("nonvoiceable") or entry.get("testOnly") or
                info.get("classification") in ("dynamic", "unresolved", "nonvoiceable") or
                (casting.owner(key) != "narrator" and not reviewed_narrator)):
            continue
        raw = entry.get("text") or ""
        if not raw.strip():
            continue
        hand = src["bark_segments_hand.json"].get(key)
        beats = hand or spoken.bark_segments(raw)
        # Preserve deliberate whole-text edits, just as Voice Lab's bark planner does.
        if not hand and key in edits and flat(edits[key]) != flat(raw):
            beats = [raw]
        rows[key] = {"k": key, "c": entry.get("kind") or "Narration", "cn": entry.get("kind") or "Narration",
                     "t": raw, "sourceKind": "bark", "sourceScenes": entry.get("scenes") or []}
        if len(beats) > 1:
            projected_segs[key] = [{"who": "gm", "t": beat} for beat in beats]
        keys = spoken.bark_segment_keys(key, len(beats))
        for take_key, text in zip(keys, beats):
            remember_text(take_key, text)
        if any((variants.get(take_key) or {}).get("v") for take_key in keys):
            raise ValueError(f"Narrator bark acquired unsupported explicit variants: {key}")
        bind(key, keys, "bark", [{"bucket": "_barks", "key": k} for k in keys])
        # The profile's bark rows are standard narrator lines. Empty barks.json avoids a
        # second UI card while this attribution preserves the existing generation guard.
        bark_speakers[key] = {"classification": "fixed", "speaker": "Narrator", "characterId": "narrator"}

    if source_snapshot(data) != source_fingerprints:
        raise ValueError("Source extraction changed while preparing; refresh again.")
    binding = {"version": 1, "game": f"srr-{game}", "profile": profile, "voice": voice,
               "sourceFingerprints": source_fingerprints, "lines": lines, "lineKinds": kinds,
               "wholeLines": whole, "sourceSlots": slots, "reviewedSources": reviewed,
               "sourceNarratorPrefix": prefix}
    return {
        "characters.json": {"characters": [{"id": "narrator", "name": "Narrator", "gender": "neutral",
            "genderEvidence": "Non-character narrative performance. The user explicitly requested the existing Tyranny narrator.",
            "lines": list(rows.values())}]},
        "line_segments.json": projected_segs, "directed.json": projected_directed,
        "variants.json": {"segments": projected_variants},
        "bark_speakers.json": {"barks": bark_speakers}, "runtime_bindings.json": binding,
        "directed_prefix.json": {"narrator": prefix} if prefix else {},
    }


def prepare(game, root=ROOT):
    root = Path(root)
    source = root / "games" / "shadowrun" / "app" / "data" / game
    profile_id = f"srr-{game}-tyranny-narrator"
    profile = root / "games" / profile_id
    source_cfg = load(root / "games" / f"srr-{game}" / "game.json", {})
    voice = (load(root / "games" / "tyranny" / "data" / "picks.json", {}).get("narrator") or {})
    if voice.get("voiceId") != VOICE_ID:
        raise ValueError("Tyranny's narrator has changed. Review the optional voice before refreshing.")
    metadata = load(root / "lab" / "voice_metadata.json", {})
    if (metadata.get(VOICE_ID) or {}).get("banned"):
        raise ValueError("The requested narrator is banned in the shared voice catalog.")
    projection = build_projection(source, game, voice)
    config = load(profile / "game.json", {})
    config.update({"name": source_cfg.get("name", f"Shadowrun {game}") + " (Tyranny narrator)",
                   "sub": "Optional narrator", "lineKeyPad": 0, "textFormat": "gm-tags",
                   "directionContentCues": False, "bannedVoices": source_cfg.get("bannedVoices") or [],
                   "optionalNarrator": {"sourceGame": f"srr-{game}",
                       "sourceDataDir": f"../shadowrun/app/data/{game}", "voiceId": VOICE_ID}})
    save(profile / "game.json", config)
    previous = load(profile / "data" / "runtime_bindings.json", {})
    for name, doc in projection.items():
        if name == "directed_prefix.json" and (profile / "data" / name).exists():
            current = load(profile / "data" / name, {})
            if current.get("narrator", "") != previous.get("sourceNarratorPrefix", ""):
                continue  # Preserve a direction prefix the user changed for this project.
        save(profile / "data" / name, doc)
    # These are the user's independent workspace. Never overwrite them during refresh.
    for name, doc in {"picks.json": {"narrator": voice}, "takes.json": {}, "text_edits.json": {},
                      "barks.json": {}, "seg_overrides.json": {}}.items():
        save(profile / "data" / name, doc, only_missing=True)
    (profile / "audio").mkdir(parents=True, exist_ok=True)
    aliases = dupes.compute(projection["characters.json"], projection["line_segments.json"],
        load(profile / "data" / "text_edits.json", {}), projection["directed.json"], {}, {},
        load(profile / "data" / "takes.json", {}), "gm-tags", 0,
        overrides=load(profile / "data" / "seg_overrides.json", {}),
        variants=projection["variants.json"]["segments"])
    save(profile / "data" / "dupes.json", aliases)
    return projection["runtime_bindings.json"]


def enqueue(root=ROOT):
    root = Path(root)
    path = root / "lab" / "voicecraft" / "narration_queue.json"
    doc = load(path, {"campaigns": []})
    entries = doc.setdefault("campaigns", [])
    existing = {(e["game"], e["charId"]) for e in entries}
    added = [{"game": f"srr-{game}-tyranny-narrator", "charId": "narrator",
              "voiceId": VOICE_ID, "voiceName": VOICE_NAME, "role": "primary"}
             for game in GAMES if (f"srr-{game}-tyranny-narrator", "narrator") not in existing]
    # Existing completed and pending campaigns retain their relative order.
    position = next((i + 1 for i, e in enumerate(entries)
                     if e.get("game") == "tyranny" and e.get("charId") == "narrator"), len(entries))
    entries[position:position] = added
    save(path, doc)
    return len(added)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", nargs="?", choices=(*GAMES, "all"), default="all")
    parser.add_argument("--enqueue", action="store_true", help="Add isolated projects after the Tyranny narrator")
    args = parser.parse_args()
    for game in GAMES if args.game == "all" else [args.game]:
        binding = prepare(game)
        keys = {key for seq in binding["lines"].values() for key in seq if key is not None}
        print(f"{binding['profile']}: {len(keys)} narrator segments, {len(binding['lines'])} runtime lines")
    if args.enqueue:
        if args.game != "all":
            parser.error("--enqueue requires all three profiles")
        print(f"Queued {enqueue()} optional narrator project(s); engine state unchanged.")


if __name__ == "__main__":
    main()
