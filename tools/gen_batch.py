#!/usr/bin/env python3
"""Drive the Voice Lab's /api/generate over a whole cast, in parallel, resumably.

Usage: gen_batch.py <lab-game-id> <charId>[,<charId>...] [--limit N] [--workers N] [--dry-run]
   e.g. gen_batch.py srr-dragonfall name_glory,name_eiger --workers 4
        gen_batch.py srr-hk --locked --workers 4 --report-json /tmp/hk-coverage.json

The lab server owns the Magnific credentials and the take store, so generation goes through it
rather than reimplementing the call here: one writer, one lock, one set of tokens. The job list is
rebuilt from disk on every run. --locked includes dialogue, explicit variants, fixed/dynamic barks,
inspection and tutorials. It checks the selected recording's voice, script hash and local file,
promotes suitable existing takes before buying more, and reports unavailable locked voices.

Text is derived with lab/spoken.py - the same module the lab and the dedup use - so what is
generated is exactly what the lab shows. Repeated lines (dupes.json) and officially voiced lines
are skipped, because the pack gets those from the canonical take and the game's own VO.
"""
import argparse, hashlib, json, math, os, queue, random, re, sys, threading, time, unicodedata, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))     # ~/dev/voices
sys.path.insert(0, os.path.join(ROOT, "lab"))
import spoken                                                      # noqa: E402
import attribution_guard                                            # noqa: E402
from bark_casting import BarkCasting

LAB = os.environ.get("LAB_URL", "http://localhost:3719")
def credits(n, voice_id=""):
    """Magnific's price for n characters — verified against simulate_cost at eight lengths.
    Locally synthesised voices cost nothing, and reporting them as spend makes the run's own
    accounting a lie."""
    if str(voice_id).startswith(("sapi_", "local_")):
        return 0          # Windows SAPI and Voice creation lab voices run on this machine
    if not str(voice_id).startswith("mag_"):
        return n          # ElevenLabs bills one credit per character, and it is a much smaller pot
    return 2 * math.ceil(math.ceil(n / 5) / 2)

ap = argparse.ArgumentParser()
ap.add_argument("game")
ap.add_argument("chars", nargs="?", default="all")
ap.add_argument("--locked", action="store_true",
                help="complete every surface owned by a character with locked casting, including barks")
ap.add_argument("--report-json", help="write the exact remaining jobs, reusable takes and blockers")
ap.add_argument("--limit", type=int, default=0)
ap.add_argument("--workers", type=int, default=4)
ap.add_argument("--dry-run", action="store_true")
# Auditions: force a voice and ignore "already has a take", so several candidates can be heard
# side by side on the same line in the lab, which is where the choice actually gets made.
ap.add_argument("--voice", help="audition voiceId for dialogue; barks always use character casting, e.g. mag_537")
ap.add_argument("--voice-name", default="")
ap.add_argument("--redo", action="store_true", help="generate even for lines that already have takes")
# A recast is not the same request as --redo. "Has a take" is true for every line of a character
# who was just recast, because the takes are all in the voice that was replaced, so a plain run
# reports the character finished and generates nothing; --redo would work but also re-buys the
# lines already remade in the new voice. This asks the only question that matters after a recast:
# is there a take in the voice this bucket is cast with NOW? Same flag, same meaning, as
# build_gen_manifest.py --recast.
ap.add_argument("--recast", action="store_true",
                help="regenerate lines that have no take in the bucket's CURRENT voice, and make "
                     "the new take the keeper")
ap.add_argument("--keys", help="comma-separated segment keys to restrict to")
ap.add_argument("--keys-file", help="JSON list (or audit records with a key field) to restrict to")
ap.add_argument("--pace", type=float, default=0.0,
                help="minimum seconds between request starts, across all workers. The provider's "
                     "cap replenishes in a lump; bursting drains it in minutes and then everything "
                     "waits. Pacing just under the ceiling keeps it flowing instead.")
ap.add_argument("--stall-minutes", type=float, default=45.0,
                help="give up if nothing at all succeeds for this long")
a = ap.parse_args()
only = set(a.keys.split(",")) if a.keys else None
if a.keys_file:
    key_doc = json.load(open(a.keys_file, encoding="utf-8"))
    file_keys = {item.get("key") if isinstance(item, dict) else item for item in key_doc}
    file_keys.discard(None)
    only = file_keys if only is None else only & file_keys

def already_voiced(entry, voice=None):
    """Is this key done, for the purposes of THIS run?"""
    ts = (entry or {}).get("takes") or []
    if a.locked or a.redo or not ts:
        return False
    if a.recast and voice and voice.get("voiceId"):
        return any(str(t.get("voiceId")) == str(voice["voiceId"]) for t in ts)
    return True


def text_hash(text):
    """The server's hash of the words a take says (lab/server.py text_hash)."""
    return hashlib.sha1(re.sub(r"\s+", " ", text or "").strip().encode()).hexdigest()[:10]


promotions = []

def needs_promoting(charId, key, entry, voice, text):
    """A recast key that HAS a take in the new voice, but is not playing it.

    already_voiced() calls such a key done, which is right - there is nothing to buy. But the
    pack ships the KEEPER, so if the keeper is still the replaced voice the recast is inaudible
    on that line, and nothing reports it: the line looks generated and the run looks complete.
    That happens whenever the voice was auditioned on a line before the cast was changed, which
    is the normal way of choosing one. Promote the existing take instead of buying a duplicate,
    and only when it says the CURRENT words - otherwise selecting it would ship stale audio, and
    the line is better off being regenerated.
    """
    if not a.recast or not voice or not voice.get("voiceId"):
        return
    ts = (entry or {}).get("takes") or []
    sel = (entry or {}).get("selected")
    cur = next((t for t in ts if t["file"] == sel), None)
    if cur and str(cur.get("voiceId")) == str(voice["voiceId"]):
        return
    want = text_hash(text)
    match = [t for t in ts
             if str(t.get("voiceId")) == str(voice["voiceId"]) and t.get("textHash") == want]
    if match:
        promotions.append({"charId": charId, "lineKey": key, "file": match[-1]["file"]})

gcfg = json.load(open(os.path.join(ROOT, "games", a.game, "game.json")))
DATA = os.path.normpath(os.path.join(ROOT, "games", a.game, gcfg.get("dataDir") or "data"))
AUDIO = os.path.normpath(os.path.join(ROOT, "games", a.game, gcfg.get("audioDir") or "audio"))
J = lambda n, d: json.load(open(os.path.join(DATA, n))) if os.path.exists(os.path.join(DATA, n)) else d

# Retired Magnific rows stay in the shared cache so released packs can display their historical
# cast correctly, but they cannot produce new audio. Treat one exactly like an uncast voice here;
# otherwise an unattended bulk run spends thousands of requests discovering the same provider
# rejection one line at a time.
_voice_catalog = {v.get("voice_id"): v for v in
                  json.load(open(os.path.join(ROOT, "lab", "magnific_voices.json"))).get("voices", [])}
def current_voice(voice):
    if not voice:
        return None
    row = _voice_catalog.get(str(voice.get("voiceId") or ""))
    # Existing recordings from a retired voice still count. In a locked coverage run, inspect
    # their keepers first and report only genuinely missing recordings as unavailable below.
    return None if row and row.get("legacy") and not a.locked else voice

_warned_no_voice = set()
def warn_no_voice(bucket, message):
    """One useful warning per uncast bucket, not one per line in a bulk run."""
    if bucket not in _warned_no_voice:
        print(message, file=sys.stderr)
        _warned_no_voice.add(bucket)

chars = J("characters.json", {"characters": []})
dynamic_dialogue = J("dialogue_speakers.json", {}).get("lines") or {}
attribution = attribution_guard.audit(chars, J("char_notes.json", {}), gcfg,
                                      J("attribution_reviews.json", {}),
                                      {"lines": dynamic_dialogue},
                                      J("barks.json", {}), J("bark_speakers.json", {}))
segs, edits = J("line_segments.json", {}), J("text_edits.json", {})
directed, spoken_ov = J("directed.json", {}), J("spoken_overrides.json", {})
takes, picks = J("takes.json", {}), J("picks.json", {})
segov = J("seg_overrides.json", {})
variants_doc = J("variants.json", {}).get("segments") or {}
directed_prefix = J("directed_prefix.json", {})
casting = BarkCasting(chars, J("barks.json", {}), J("bark_speakers.json", {}).get("barks", {}),
                      J("merges.json", {}), picks)
canonical_character_id = casting.canonical

def bark_character_id(speaker):
    return casting.name_owners.get(speaker) or casting.character_id(speaker)

def bark_owner_id(speaker, explicit=None):
    return casting.name_owners.get(speaker) or casting.character_id(speaker, explicit)

aliases = (J("dupes.json", {}).get("aliases") or {})
official = set(J("official_keys.json", []))
fmt = gcfg.get("textFormat") or "quotes"
pad = gcfg.get("lineKeyPad")
pad = 4 if pad is None else int(pad)

# Barks use speaker names and a shared take bucket. Character runs include them automatically;
# the older _barks:<Speaker Name> selector remains available for a bark-only run.
BARK_PREFIX = "_barks:"

def bark_jobs(speaker_query=None, owners=None):
    barks = J("barks.json", {})
    doc = J("bark_segments.json", {})
    beats, aliases = doc.get("beats") or {}, doc.get("aliases") or {}
    bt = takes.get("_barks") or {}
    speakers = J("bark_speakers.json", {}).get("barks") or {}
    want = speaker_query.lower() if speaker_query is not None else None
    out = []
    for key, b in barks.items():
        sp_name = (b.get("speaker") or "")
        info = speakers.get(key) or {}
        cid = bark_owner_id(sp_name, b.get("characterId") or info.get("characterId"))
        if (b.get("nonverbal") or b.get("nonvoiceable")
                or info.get("classification") in ("dynamic", "nonvoiceable")
                or (want is not None and not sp_name.lower().startswith(want))
                or (owners is not None and cid not in owners)):
            continue
        keys = [f"{key}~g{i}" for i in range(len(beats[key]))] if key in beats else [key]
        texts = beats.get(key) or [b.get("text") or ""]
        for sk, raw in zip(keys, texts):
            # --keys was only ever applied to the cast walk, so a bark run silently ignored it and
            # queued EVERY unvoiced bark of that speaker. Asking for 13 Hong Kong museum tags would
            # have bought 220 segments / ~72k credits instead. Honour it here too.
            if only is not None and sk not in only:
                continue
            if aliases.get(sk):                      # the same words voiced under another key
                continue
            text = spoken.effective_text(sk, raw, edits, directed)
            prefix = directed_prefix.get(cid) or ""
            if prefix and not text.startswith(prefix):
                text = prefix + text
            text = re.sub(r"\s+", " ", text or "").strip()
            if not text or not re.search(r"[^\W_]", re.sub(r"\[[^\]]*\]", "", text)):
                continue
            # Same rule the inspect walk below applies, and it was missing here: a bark still
            # holding a template variable would be generated with the token IN it, i.e. a voice
            # reading "Ancient Vase: yen dollar-paren-scene-dot-Museum underscore Value..." aloud.
            # Hong Kong's museum price tags are thirteen of these, and their values are runtime
            # ints with no closed set, so there is nothing to substitute - silence is the only
            # correct output until someone writes a spoken form in text_edits.json.
            if re.search(r"\$\+*\(", text):
                print(f"  SKIP {sk}: unresolved variable — {text[:60]}", file=sys.stderr)
                continue
            # One cast choice for all of this character's dialogue and barks.
            voice = current_voice(picks.get(cid))
            if not voice:
                warn_no_voice(f"bark:{sp_name}", f"  WARN: no current voice for bark speaker '{sp_name}'")
                break
            # after the voice, not before it: whether this bark still needs generating depends on
            # which voice it was made in once --recast is in play
            if already_voiced(bt.get(sk), voice):
                continue
            out.append({"charId": "_barks", "lineKey": sk, "text": text,
                        "voiceId": voice["voiceId"], "voiceName": voice.get("voiceName"),
                        "speakerId": cid})
    return out

# Inspect one-liners are a third surface, alongside dialogue and barks: the floating GM text the
# game shows when you examine a prop. They live in inspect.json keyed insp_<md5 of the raw
# inspectText>, are stored in the narrator's take bucket, and the plugin hashes the runtime string
# to find them. Nothing generated them - the lab has no inspect page and this driver had no path -
# so all 74 of Dragonfall's sat silent while every audit called the game fully voiced, because an
# audit that walks characters[] cannot see a surface that is not in characters[].
INSPECT_ID = "_inspect"
# The engine's own help-screen tutorials (tutorials.json, keyed tut_<md5>). A fourth surface, and
# the last one nothing could reach: they are not scene data, so no extractor saw them.
TUTORIAL_ID = "_tutorial"

def tutorial_jobs():
    tut = J("tutorials.json", {})
    done = takes.get("narrator") or {}
    voice = current_voice(picks.get(bark_character_id("Tutorial")))
    out = []
    for key, entry in tut.items():
        if only is not None and key not in only:
            continue
        if entry.get("nonverbal"):
            continue
        if already_voiced(done.get(key), voice):
            continue
        text = spoken.effective_text(key, entry.get("text") or "", edits, directed)
        prefix = directed_prefix.get("bark:Tutorial") or ""
        if prefix and not text.startswith(prefix):
            text = prefix + text
        text = re.sub(r"\s+", " ", text or "").strip()
        if not text or not re.search(r"[^\W_]", re.sub(r"\[[^\]]*\]", "", text), re.UNICODE):
            continue
        v = current_voice({"voiceId": a.voice, "voiceName": a.voice_name or a.voice} if a.voice
                          else segov.get(key) or voice)
        if not v:
            warn_no_voice("tutorials", "  WARN: no current voice for tutorials"); break
        out.append({"charId": "narrator", "lineKey": key, "text": text,
                    "voiceId": v["voiceId"], "voiceName": v.get("voiceName")})
    return out


def inspect_jobs():
    insp = J("inspect.json", {})
    done = takes.get("narrator") or {}
    voice = current_voice(picks.get("narrator"))
    out = []
    for key, entry in insp.items():
        # the voice first: after a recast, whether a key still needs generating depends on it
        v = current_voice({"voiceId": a.voice, "voiceName": a.voice_name or a.voice} if a.voice
                          else segov.get(key) or voice)
        declared_variants = (variants_doc.get(key) or {}).get("v") or {}
        if not declared_variants and already_voiced(done.get(key), v):
            continue
        raw = entry.get("spoken") if isinstance(entry, dict) else entry
        text = spoken.effective_text(key, raw, edits, directed)
        text = re.sub(r"\s+", " ", text or "").strip()
        if not text or not re.search(r"[^\W_]", re.sub(r"\[[^\]]*\]", "", text), re.UNICODE):
            continue
        # A template variable here is not a name we can resolve: scene.CafeSpecial is re-set eight
        # times as you play (caramel soykaf, apple pie chai, Wyrm-Rock energy cola...). One clip
        # cannot be right for all of them, and speaking the wrong drink over the on-screen text is
        # worse than silence, so leave it unvoiced rather than guess.
        if re.search(r"\$\+*\(", text) and not declared_variants:
            print(f"  SKIP {key}: unresolved variable — {text[:60]}", file=sys.stderr)
            continue
        if not v and not declared_variants:
            warn_no_voice("inspect", "  WARN: no current narrator voice for inspect lines"); break
        if declared_variants:
            # A closed value set is stored only under explicit runtime keys. The plain inspect key
            # remains a text template and is never generated.
            for vid, vtext in declared_variants.items():
                vk = f"{key}#{vid}"
                if only is not None and vk not in only:
                    continue
                variant_voice = current_voice({"voiceId": a.voice, "voiceName": a.voice_name or a.voice}
                                              if a.voice else segov.get(vk) or segov.get(key) or voice)
                if not variant_voice:
                    warn_no_voice("inspect", "  WARN: no current narrator voice for inspect variants")
                    continue
                if already_voiced(done.get(vk), variant_voice):
                    continue
                vtext = spoken.variant_effective_text(key, vk, vtext, edits, directed)
                prefix = directed_prefix.get("narrator") or ""
                if prefix and not vtext.startswith(prefix):
                    vtext = prefix + vtext
                vtext = re.sub(r"\s+", " ", vtext or "").strip()
                if vtext:
                    out.append({"charId": "narrator", "lineKey": vk, "text": vtext,
                                "voiceId": variant_voice["voiceId"], "voiceName": variant_voice.get("voiceName")})
            continue
        if only is not None and key not in only:
            continue
        prefix = directed_prefix.get("narrator") or ""
        if prefix and not text.startswith(prefix):
            text = prefix + text
        out.append({"charId": "narrator", "lineKey": key, "text": text,
                    "voiceId": v["voiceId"], "voiceName": v.get("voiceName")})
    return out

# Some packs keep the narrator as a top-level object rather than a cast entry (the Shadowrun
# extractors do), so a plain characters[] lookup cannot see them at all - and the narrator is the
# single largest speaking part in the game. Normalise the same way lab/dupes.py and the server do.
cast = list(chars.get("characters") or [])
_n = chars.get("narrator")
if isinstance(_n, dict) and not any(c.get("id") == "narrator" for c in cast):
    cast.insert(0, {"id": "narrator", "name": _n.get("name") or "Narrator (GM)",
                    "lines": _n.get("lines") or []})
by_id = {c["id"]: c for c in cast}
jobs = []
wanted = [x for x in a.chars.split(",")
          if not x.startswith(BARK_PREFIX) and x not in (INSPECT_ID, TUTORIAL_ID)]
if "all" in wanted:
    wanted = list(by_id)
if a.locked:
    locks = J("voice_locks.json", {})
    scope = set(by_id) | set(picks) | {bark_character_id(b.get("speaker") or "") for b in J("barks.json", {}).values()}
    locked = scope - set(locks.get("unlocked") or []) if locks.get("all") else set(locks.get("locked") or [])
    wanted = sorted({canonical_character_id(cid) for cid in locked}
                    & (scope if a.chars == "all" else set(wanted)))
for spec in a.chars.split(","):
    if spec.startswith(BARK_PREFIX):
        jobs += bark_jobs(spec[len(BARK_PREFIX):], owners=set(wanted) if a.locked else None)
    elif spec == INSPECT_ID:
        if not a.locked or "narrator" in wanted:
            jobs += inspect_jobs()
    elif spec == TUTORIAL_ID:
        if not a.locked or "narrator" in wanted:
            jobs += tutorial_jobs()
for cid in wanted:
    if cid not in by_id and not cid.startswith("bark:"):
        print(f"  WARN: no character '{cid}'", file=sys.stderr)
# Asking for a character includes all of their voiceable surfaces. Previously fixed barks
# required a separate, easily forgotten _barks:Name invocation.
jobs += bark_jobs(owners=set(wanted))
if "narrator" in wanted:
    jobs += inspect_jobs()
if "narrator" in wanted or "bark:Tutorial" in wanted:
    jobs += tutorial_jobs()
# A take store bucket is not the same thing as the character who owns the line. Narration is the
# case that matters: {{GM}} segments inside anyone's dialogue belong to the 'narrator' bucket, and
# in Dragonfall that is three quarters of everything the narrator says. Walking only the requested
# character's own lines made all of it unreachable - the same shape of bug as the narrator not
# being in characters[] at all. So scan every line and keep the segments whose BUCKET was asked for.
for owner in cast:
    ocid = owner.get("id")
    for line in owner.get("lines") or []:
        key = spoken.line_key(line, pad)
        if line.get("locked") or line.get("nonvoiceable") or key.split("~")[0] in official:
            continue
        for bucket, sk, raw in spoken.segments_for(ocid, key, line, segs, fmt, spoken_ov):
            if bucket not in wanted:
                continue
            cid = bucket
            alias, done = aliases.get(cid) or {}, takes.get(cid) or {}
            requested_base = only is None or sk in only
            requested_variants = only is None or any(k.startswith(sk + "#") for k in only)
            if not requested_base and not requested_variants:
                continue
            if alias.get(sk):
                # Duplicate identity includes every declared variant's resolved text. The
                # canonical segment owns both the plain key (for non-variable lines) and all
                # explicit #variant keys; never buy parallel takes for the duplicate node.
                continue
            text = spoken.effective_text(sk, raw, edits, directed)
            if not text.strip():
                continue
            # Nothing to say: the segment is punctuation or bare markup like '>><<', which the
            # extractor keeps because it is part of the on-screen text. Direction tags are not
            # spoken either, so a segment with no letters or digits outside them yields silence -
            # SAPI returns an empty wav and a neural voice bills for a shrug. Seven of these exist
            # in Dragonfall and each was a hard failure that no number of retries could clear.
            if not re.search(r"[^\W_]", re.sub(r"\[[^\]]*\]", "", text), re.UNICODE):
                continue
            declared_variants = (variants_doc.get(sk, {}).get("v") or {})
            voice = current_voice({"voiceId": a.voice, "voiceName": a.voice_name or a.voice}
                                  if a.voice else segov.get(sk) or picks.get(cid))
            if not voice and not declared_variants:
                warn_no_voice(cid, f"  WARN: {cid} has no current voice — skipped")
                break
            # Variable-bearing segments are addressed only through explicit #variant keys. Their
            # plain key is a shared text/direction template in Voice Lab, never a generatable or
            # shippable fallback. Non-varying segments continue to use their plain key.
            if requested_base and not declared_variants:
                if not already_voiced(done.get(sk), voice):
                    jobs.append({"charId": cid, "lineKey": sk, "text": text,
                                 "voiceId": voice["voiceId"], "voiceName": voice.get("voiceName")})
                else:
                    needs_promoting(cid, sk, done.get(sk), voice, text)
            # Template-variable variants: the same segment said once per value the game can
            # substitute (five metatypes, two genders...). Keyed "<segKey>#<variantId>"; the pack
            # ships only these explicit variants for a variable-bearing segment.
            for vid, vtext in declared_variants.items():
                vk = f"{sk}#{vid}"
                if only is not None and vk not in only:
                    continue
                variant_voice = current_voice(
                    {"voiceId": a.voice, "voiceName": a.voice_name or a.voice} if a.voice
                    else segov.get(vk) or segov.get(sk) or picks.get(cid))
                if not variant_voice:
                    warn_no_voice(cid, f"  WARN: {cid} has no current voice — skipped")
                    break
                if alias.get(vk) or already_voiced(done.get(vk), variant_voice):
                    continue
                vtext = spoken.variant_effective_text(sk, vk, vtext, edits, directed)
                prefix = directed_prefix.get(cid) or ""
                if prefix and not vtext.startswith(prefix):
                    vtext = prefix + vtext
                vtext = re.sub(r"\s+", " ", vtext or "").strip()
                # Materialize every declared runtime variant, even when two resolved forms happen
                # to contain the same words. Completeness is per explicit runtime key.
                if not vtext:
                    continue
                jobs.append({"charId": cid, "lineKey": vk, "text": vtext,
                             "voiceId": variant_voice["voiceId"],
                             "voiceName": variant_voice.get("voiceName")})
# Runtime party slots are stored once as source text but generated once per eligible speaker. They
# do not enter characters[] because that would give the same node several static owners; this is
# the qualified equivalent of the ordinary cast walk above.
for base_key, info in dynamic_dialogue.items():
    raw = ((spoken_ov.get(base_key) or {}).get("spoken") or info.get("text") or "")
    for candidate in info.get("candidates") or []:
        cid, runtime = candidate.get("characterId"), candidate.get("runtimeKey")
        if cid not in wanted or not runtime:
            continue
        qkey = f"{base_key}@{runtime}"
        if only is not None and qkey not in only:
            continue
        voice = current_voice({"voiceId": a.voice, "voiceName": a.voice_name or a.voice}
                              if a.voice else segov.get(qkey) or picks.get(cid))
        if not voice:
            warn_no_voice(cid, f"  WARN: {cid} has no current voice — skipped")
            continue
        if already_voiced((takes.get(cid) or {}).get(qkey), voice):
            continue
        text = spoken.effective_text(qkey, raw, edits, directed)
        prefix = directed_prefix.get(cid) or ""
        if prefix and not text.startswith(prefix):
            text = prefix + text
        text = re.sub(r"\s+", " ", text or "").strip()
        if text and not re.search(r"\$\+*\(", text):
            jobs.append({"charId": cid, "lineKey": qkey, "text": text,
                         "voiceId": voice["voiceId"], "voiceName": voice.get("voiceName")})

# Actor-targeted barks can also resolve only at runtime. They use the same qualified-key contract
# as dynamic dialogue, but live in the shared _barks take bucket. The old cast walk never reached
# them: Gaichu's "HKPF is inbound" row was visible on his profile yet a locked-cast batch omitted it.
dynamic_barks = J("bark_speakers.json", {}).get("barks") or {}
raw_barks = J("barks.json", {})
for base_key, info in dynamic_barks.items():
    if info.get("classification") != "dynamic":
        continue
    raw = info.get("text") or (raw_barks.get(base_key) or {}).get("text") or ""
    for candidate in info.get("candidates") or []:
        cid, runtime = bark_owner_id(candidate.get("actorName") or "", candidate.get("characterId")), candidate.get("runtimeKey")
        if cid not in wanted or not runtime:
            continue
        qkey = f"{base_key}@{runtime}"
        if only is not None and qkey not in only:
            continue
        voice = current_voice(picks.get(cid))
        if not voice:
            warn_no_voice(cid, f"  WARN: {cid} has no current voice — skipped")
            continue
        text = spoken.effective_text(qkey, spoken.effective_text(base_key, raw, edits, directed), edits, directed)
        prefix = directed_prefix.get(cid) or ""
        if prefix and not text.startswith(prefix):
            text = prefix + text
        text = re.sub(r"\s+", " ", text or "").strip()
        if not text or re.search(r"\$\+*\(", text):
            continue
        entry = (takes.get("_barks") or {}).get(qkey)
        if not already_voiced(entry, voice):
            jobs.append({"charId": "_barks", "lineKey": qkey, "text": text,
                         "voiceId": voice["voiceId"], "voiceName": voice.get("voiceName"),
                         "speakerId": cid})
        else:
            needs_promoting("_barks", qkey, entry, voice, text)
if os.environ.get("GEN_BREAKDOWN"):
    v=[j for j in jobs if "#" in j["lineKey"]]
    print(f"  breakdown: {len(jobs)-len(v)} generic, {len(v)} variant clips", file=sys.stderr)
jobs = list({(j["charId"], j["lineKey"]): j for j in jobs}.values())
coverage = {"required": len(jobs), "selected": 0}
if a.locked:
    remaining = []
    for job in jobs:
        entry = (takes.get(job["charId"]) or {}).get(job["lineKey"]) or {}
        expected = text_hash(job["text"])
        matches = [t for t in entry.get("takes") or []
                   if t.get("voiceId") == job["voiceId"]
                   and t.get("textHash") in (None, expected)
                   and os.path.isfile(os.path.join(AUDIO, t.get("file") or ""))]
        if not a.redo and matches and not attribution_guard.generation_issue(
                attribution, job["charId"], job["lineKey"]):
            if any(t["file"] == entry.get("selected") for t in matches):
                coverage["selected"] += 1
            else:
                promotions.append({"charId": job["charId"], "lineKey": job["lineKey"],
                                   "file": matches[-1]["file"]})
        else:
            remaining.append(job)
    jobs = remaining

# Paid generation has two independent attribution gates: filter here so the estimate and queue are
# truthful, and enforce again in lab/server.py so stale clients and hand-written requests cannot
# bypass the preflight. A blocked job costs zero and stays visibly unfinished for human review.
safe_jobs, blocked_jobs = [], []
for job in jobs:
    issue = attribution_guard.generation_issue(
        attribution, job["charId"], job["lineKey"])
    if not issue and (_voice_catalog.get(job["voiceId"]) or {}).get("legacy"):
        issue = "The locked voice is no longer offered by its provider: " + (job.get("voiceName") or job["voiceId"])
    if not issue and any(v.get("voiceId") == job["voiceId"] for v in gcfg.get("bannedVoices") or []):
        issue = "The assigned voice is banned for this game: " + (job.get("voiceName") or job["voiceId"])
    (blocked_jobs if issue else safe_jobs).append((job, issue) if issue else job)
jobs = safe_jobs
if a.report_json:
    with open(a.report_json, "w") as f:
        json.dump({"coverage": coverage, "jobs": jobs, "promotions": promotions,
                   "blocked": [{**j, "reason": issue} for j, issue in blocked_jobs],
                   "noVoice": sorted(_warned_no_voice)}, f, ensure_ascii=False, indent=2)
if a.limit:
    jobs = jobs[:a.limit]
if blocked_jobs:
    print(f"  BLOCKED {len(blocked_jobs)} segment(s) by attribution or voice availability:", file=sys.stderr)
    for job, issue in blocked_jobs[:25]:
        print(f"    {job['charId']}/{job['lineKey']}: {issue}", file=sys.stderr)
    if len(blocked_jobs) > 25:
        print(f"    ...and {len(blocked_jobs) - 25} more", file=sys.stderr)

est = sum(credits(len(j["text"]), j["voiceId"]) for j in jobs)
print(f"{len(jobs)} segments, {sum(len(j['text']) for j in jobs):,} chars, ~{est:,} credits"
      + (f", {len(promotions)} already voiced but not selected" if promotions else ""))
if a.dry_run:
    for p in promotions:
        print(f"  would promote {p['charId']} {p['lineKey']} -> {os.path.basename(p['file'])}")
    sys.exit(0)

# Costs nothing and must happen even when there is nothing to generate: these lines are the ones
# that look finished and are not.
for p in promotions:
    try:
        req = urllib.request.Request(f"{LAB}/api/take/select",
                                     data=json.dumps({**p, "game": a.game}).encode(),
                                     headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=60).read()
        print(f"  promoted {p['charId']} {p['lineKey']} -> {os.path.basename(p['file'])}")
    except Exception as e:
        print(f"  WARN: could not promote {p['lineKey']}: {e}", file=sys.stderr)
if not jobs:
    sys.exit(0)

q = queue.Queue()
for j in jobs:
    q.put(j)
lock = threading.Lock()
state = {"ok": 0, "fail": 0, "spent": 0, "throttled": 0}
t0 = time.time()
failures = []

def post(job):
    body = json.dumps({**job, "game": a.game, "stability": 0}).encode()
    req = urllib.request.Request(f"{LAB}/api/generate", data=body,
                                 headers={"Content-Type": "application/json"})
    try:
        # A paid take can be waiting for end-click repair after the provider finishes.
        # Keep the client alive for the server's queue + processing + cleanup allowance.
        timeout = 300 + (740 if gcfg.get('audioCleanup') else 0)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        # The server answers a refused generation with 502 AND a JSON body saying why. urlopen
        # raises before that body is read, so every such line was reported as a bare
        # "HTTP Error 502: Bad Gateway" - which is exactly the message the server was changed to
        # stop giving. Read the body and hand back the real reason.
        try:
            return json.loads(e.read())
        except Exception:
            return {"error": f"HTTP {e.code}"}

throttled_until = [0.0]                 # shared: one worker hitting the cap pauses all of them
next_start = [0.0]                      # shared: proactive pacing, see --pace
last_success = [time.time()]
pace_lock = threading.Lock()

def is_throttle(msg):
    m = (msg or "").lower()
    return "too many" in m or "rate limit" in m or "-32000" in m

def take_slot():
    """Space request starts out across all workers."""
    if a.pace <= 0:
        return
    while True:
        with pace_lock:
            now = time.time()
            if now >= next_start[0]:
                next_start[0] = max(now, next_start[0]) + a.pace
                return
            wait = next_start[0] - now
        time.sleep(min(wait, 5))

def worker():
    while True:
        try:
            job = q.get_nowait()
        except queue.Empty:
            return
        err = None
        # A throttle is never a failed line and never costs the job an attempt: it goes back on
        # the queue and something else is tried meanwhile. Only genuine errors are retried a fixed
        # number of times and then given up on. An earlier version spent its attempts sleeping
        # through a closed quota and then marked the line failed, which lost 1,900 of them.
        for attempt in range(3):
            nap = throttled_until[0] - time.time()
            if nap > 0:
                time.sleep(min(nap, 30) + random.uniform(0, 3))   # jitter: avoid a thundering herd
            take_slot()
            try:
                res = post(job)
                # --voice means this is an AUDITION: several candidates on one line, compared in
                # the lab. The keeper is the user's decision there, so forcing it here would mean
                # whichever candidate ran last silently became the shipped take.
                if res.get("ok") and (a.locked or a.redo or a.recast) and not a.voice and res.get("file"):
                    # A retake does not become the keeper on its own: /api/generate only fills
                    # `selected` when it was empty, so that auditioning in the lab never silently
                    # replaces a chosen take. But --redo exists precisely because the current
                    # keeper is wrong - it was made from a script that has since changed - so
                    # leaving it selected reships the audio this run was meant to replace. That
                    # happened three times before this line existed. --recast is the same story
                    # with a different cause: the keeper is in the voice that was just replaced,
                    # and a recast nobody can hear is not a recast.
                    try:
                        sel = json.dumps({"game": a.game, "charId": job["charId"],
                                          "lineKey": job["lineKey"], "file": res["file"]}).encode()
                        urllib.request.urlopen(urllib.request.Request(
                            f"{LAB}/api/take/select", data=sel,
                            headers={"Content-Type": "application/json"}), timeout=60).read()
                    except Exception as e:
                        print(f"  WARN: generated but could not select {job['lineKey']}: {e}",
                              file=sys.stderr)
                if res.get("error"):
                    err = res["error"]
                    if is_throttle(err):
                        with lock:
                            throttled_until[0] = max(throttled_until[0], time.time() + 30)
                            state["throttled"] += 1
                        q.put(job)                # try it again later, behind the rest
                        err = "__requeued__"
                        break
                    continue                      # a real error: retry
                err = None
                break
            except Exception as e:
                err = str(e)
                time.sleep(2 * (attempt + 1))
        with lock:
            if err == "__requeued__":
                pass
            elif err:
                state["fail"] += 1
                failures.append((job["charId"], job["lineKey"], err[:120]))
            else:
                state["ok"] += 1
                state["spent"] += credits(len(job["text"]), job["voiceId"])
                last_success[0] = time.time()
            if time.time() - last_success[0] > a.stall_minutes * 60:
                print(f"  STOPPING: nothing has succeeded for {a.stall_minutes:.0f} min — "
                      f"the quota looks closed. Re-run later to resume.", flush=True)
                while not q.empty():
                    try: q.get_nowait()
                    except queue.Empty: break
                return
            n = state["ok"] + state["fail"]
            if n % 25 == 0 or n == len(jobs):
                el = time.time() - t0
                rate = n / el if el else 0
                left = (len(jobs) - n) / rate if rate else 0
                print(f"  {n}/{len(jobs)}  ok={state['ok']} fail={state['fail']} thr={state['throttled']} "
                      f"~{state['spent']:,} credits  {rate:.2f}/s  eta {left/60:.0f} min", flush=True)
        q.task_done()

ts = [threading.Thread(target=worker, daemon=True) for _ in range(a.workers)]
[t.start() for t in ts]
[t.join() for t in ts]
print(f"\ndone in {(time.time()-t0)/60:.1f} min: {state['ok']} generated, {state['fail']} failed, "
      f"~{state['spent']:,} credits spent")
if failures:
    print("failures (re-run this command to retry them):")
    for c, k, e in failures[:25]:
        print(f"   {c}/{k}: {e}")
