#!/usr/bin/env python3
"""Build the exact Dragonfall TTS jobs created by bark speaker attribution.

Fixed barks are regenerated when their selected take is not in the proven speaker's current voice.
Dynamic barks emit one ``bark_<hash>@<runtime actor>`` job per eligible cast party member.  Hong
Kong can run this in --dry-metadata mode to audit its eventual work without emitting jobs.
"""
import argparse
import hashlib
import json
import os
import re
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "lab")))
from bark_casting import BarkCasting


def load(root, name, default=None):
    p = os.path.join(root, name)
    return json.load(open(p)) if os.path.exists(p) else default


def text_hash(t):
    return hashlib.sha1(re.sub(r"\s+", " ", t or "").strip().encode()).hexdigest()[:10]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("game", choices=("dragonfall", "hk"))
    ap.add_argument("--dry-metadata", action="store_true")
    ap.add_argument("--force-key", action="append", default=[],
                    help="emit this exact base or speaker-qualified key even when its keeper is current")
    a = ap.parse_args()
    root = os.path.join(os.path.dirname(__file__), "..", "app", "data", a.game)
    speakers = load(root, "bark_speakers.json", {}).get("barks", {})
    chars = load(root, "characters.json", {"characters": []})
    by_name = {c["name"]: c["id"] for c in chars.get("characters", [])}
    picks = load(root, "picks.json", {})
    casting = BarkCasting(chars, load(root, "barks.json", {}), speakers, load(root, "merges.json", {}), picks)
    prefixes = load(root, "directed_prefix.json", {})
    edits = load(root, "text_edits.json", {})
    directed = load(root, "directed.json", {})
    takes = load(root, "takes.json", {}).get("_barks", {})

    def current_voice(key, expected_text):
        ent = takes.get(key) or {}
        selected = ent.get("selected")
        return next((t.get("voiceId") for t in ent.get("takes", [])
                     if t.get("file") == selected and t.get("textHash") in (None, text_hash(expected_text))), None)

    def job_text(key, cid=None):
        base = key.split("@", 1)[0]
        raw = speakers.get(base, {}).get("text", "")
        # Match Voice Lab: a qualified row owns its edit/direction and otherwise inherits its
        # base script. Editing Gobbet must not silently change Gaichu's performance.
        inherited = edits.get(base, directed.get(base, raw))
        spoken = re.sub(r"\s+", " ", edits.get(key, directed.get(key, inherited)) or "").strip()
        prefix = prefixes.get(cid or "") or ""
        return prefix + spoken if prefix and not spoken.startswith(prefix) else spoken

    jobs = []
    for key, info in sorted(speakers.items()):
        spoken = job_text(key)
        if not spoken or re.search(r"\$\+*\(", spoken): continue
        if info.get("classification") == "fixed":
            cid = casting.owner(key)
            spoken = job_text(key, cid)
            voice = casting.voice(key)
            if not voice or (key not in a.force_key and current_voice(key, spoken) == voice.get("voiceId")): continue
            jobs.append({"lineKey": key, "baseKey": key, "speaker": info.get("speaker"),
                         "text": spoken, **voice})
        else:
            for c in info.get("candidates", []):
                qkey = key + "@" + c["runtimeKey"]
                spoken = job_text(qkey, casting.owner(qkey))
                voice = casting.voice(qkey)
                if not voice or (qkey not in a.force_key and current_voice(qkey, spoken) == voice.get("voiceId")): continue
                jobs.append({"lineKey": qkey, "baseKey": key, "speaker": c.get("actorName"),
                             "characterId": c.get("characterId"), "runtimeKey": c["runtimeKey"],
                             "text": spoken, **voice})
    out = os.path.join(os.path.dirname(__file__), "gen", f"bark_speaker_jobs_{a.game}.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    if not a.dry_metadata:
        with open(out, "w") as f: json.dump(jobs, f, ensure_ascii=False, indent=1)
    from collections import Counter
    print(f"{a.game}: {len(jobs)} bark-speaker generation jobs, {sum(len(j['text']) for j in jobs)} chars")
    print("by voice:", dict(Counter(j.get("voiceName") for j in jobs)))
    if not a.dry_metadata: print("wrote", out)


if __name__ == "__main__":
    main()
