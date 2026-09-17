#!/usr/bin/env python3
"""Audit every extracted runtime line against the built pack, including surfaces with no takes."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import re


def load(folder, name, default=None):
    path = folder / name
    return json.loads(path.read_text()) if path.exists() else ({} if default is None else default)


def required_keys(data):
    chars = load(data, "characters.json")
    segments = load(data, "line_segments.json")
    variants = load(data, "variants.json").get("segments") or {}
    speakers = load(data, "bark_speakers.json").get("barks") or {}
    dynamic = load(data, "dialogue_speakers.json").get("lines") or {}
    requirements, forbidden, exclusions, unconfigured = {}, set(), [], []
    cast = chars.get("characters", []) + [dict(chars.get("narrator") or {}, id="narrator")]
    for character in cast:
        for line in character.get("lines") or []:
            key = f"{line['c']}_{line['n']}"
            if line.get("runtimeActorId"):
                forbidden.add(key)
                key += "@" + line["runtimeActorId"]
            if line.get("nonvoiceable") or not re.search(r"\w", re.sub(r"\{\{.*?\}\}", "", line.get("t") or "")):
                exclusions.append({"key": key, "reason": line.get("nonvoiceableReason") or "No spoken text"})
                continue
            parts = segments.get(key) or []
            char_count = sum(p.get("who") == "char" for p in parts)
            gi = ci = 0
            segment_keys = []
            for part in parts:
                if part.get("who") == "gm":
                    segment_keys.append(f"{key}~g{gi}"); gi += 1
                else:
                    segment_keys.append(key if char_count == 1 else f"{key}~c{ci}"); ci += 1
            if not segment_keys:
                segment_keys = [key]
            ids = {vid for segment in segment_keys for vid in (variants.get(segment) or {}).get("v") or {}}
            keys = [key + "#" + vid for vid in sorted(ids)] if ids else [key]
            if ids:
                forbidden.add(key)
            for runtime in keys:
                requirements[runtime] = {"surface": "dialogue", "character": character.get("name"),
                                         "sourceKey": key, "text": line.get("t")}
    for line in (chars.get("unattributed") or {}).get("lines") or []:
        key = f"{line['c']}_{line['n']}"
        if key in dynamic:
            continue
        if line.get("nonvoiceable"):
            exclusions.append({"key": key, "reason": line.get("nonvoiceableReason") or "Nonvoiceable"})
        else:
            requirements[key] = {"surface": "unattributed dialogue", "character": "Unassigned",
                                 "sourceKey": key, "text": line.get("t")}
    for key, info in dynamic.items():
        forbidden.add(key)
        for candidate in info.get("candidates") or []:
            requirements[key + "@" + candidate["runtimeKey"]] = {
                "surface": "runtime dialogue", "character": candidate.get("actorName"), "sourceKey": key}
    for key, bark in load(data, "barks.json").items():
        if bark.get("nonvoiceable") or bark.get("nonverbal"):
            exclusions.append({"key": key, "reason": bark.get("attributionReason") or "Non-speech text"})
            forbidden.add(key)
            continue
        info = speakers.get(key) or {}
        if info.get("classification") == "dynamic":
            forbidden.add(key)
            for candidate in info.get("candidates") or []:
                requirements[key + "@" + candidate["runtimeKey"]] = {
                    "surface": "runtime bark", "character": candidate.get("actorName"),
                    "sourceKey": key, "text": bark.get("text")}
        else:
            requirements[key] = {"surface": bark.get("kind") or "bark", "character": bark.get("speaker"),
                                 "sourceKey": key, "text": bark.get("text"), "attribution": info.get("classification")}
        unconfigured.extend({"sourceKey": key, "text": bark.get("text"), **target}
                            for target in info.get("unvoicedTargets") or [])
    for file, surface, character in [("inspect.json", "inspection", "Narrator"),
                                      ("tutorials.json", "help tutorial", "Tutorial")]:
        for key, entry in load(data, file).items():
            if isinstance(entry, dict) and entry.get("nonvoiceable"):
                continue
            ids = (variants.get(key) or {}).get("v") or {}
            if ids:
                forbidden.add(key)
            for runtime in ([key + "#" + vid for vid in ids] if ids else [key]):
                requirements[runtime] = {"surface": surface, "character": character, "sourceKey": key}
    return requirements, forbidden, exclusions, unconfigured


def build_report(data, pack_dir, game):
    """One coverage definition for the CLI and the live Voice Lab inspection view."""
    data, pack_dir = Path(data), Path(pack_dir)
    needed, forbidden, exclusions, unconfigured = required_keys(data)
    pack = load(pack_dir, "voicepack.json").get("lines") or {}
    # Read the directory once; thousands of separate stats would make the live view slow.
    available = {"clips/" + p.name for p in (pack_dir / "clips").glob("*.ogg") if p.is_file()}
    missing_audio = sorted({clip for clips in pack.values() for clip in clips if clip not in available})
    missing = [{"key": key, **info,
                "reason": "Packed audio file is missing" if pack.get(key) else
                          "Speaker attribution requires review" if info.get("attribution") == "unresolved" else
                          "No complete recording in the built voice pack"}
               for key, info in needed.items()
               if not pack.get(key) or any(clip not in available for clip in pack[key])]
    counts = Counter(info["surface"] for info in needed.values())
    missing_counts = Counter(info["surface"] for info in missing)
    return {"game": game, "checkedAtUTC": datetime.now(timezone.utc).isoformat(),
              "requiredRuntimeLines": len(needed),
              "packedRuntimeLines": len(needed) - len(missing),
              "surfaces": {k: {"required": n, "packed": n - missing_counts[k]} for k, n in counts.items()},
              "missingRuntimeLines": missing, "forbiddenPackedKeys": sorted(forbidden & pack.keys()),
              "unconfiguredRuntimeSpeakers": unconfigured, "excludedNonvoiceable": exclusions,
              "missingAudioFiles": missing_audio,
              "fullyVoiced": not missing and not unconfigured and not missing_audio and not (forbidden & pack.keys())}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("game", choices=["dms", "dragonfall", "hk"])
    ap.add_argument("--output")
    args = ap.parse_args()
    root = Path(__file__).resolve().parents[1]
    report = build_report(root / "app/data" / args.game, root / "voicepack" / args.game, args.game)
    if args.output:
        Path(args.output).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({k: v for k, v in report.items() if k not in ("missingRuntimeLines", "excludedNonvoiceable")}, indent=2))
    print(f"Missing runtime lines: {len(report['missingRuntimeLines'])}; nonvoiceable exclusions: {len(report['excludedNonvoiceable'])}")
    raise SystemExit(0 if report["fullyVoiced"] else 1)


if __name__ == "__main__":
    main()
