#!/usr/bin/env python3
"""Import completed Magnific bark-speaker MP3s into takes.json and select them."""
import argparse
import glob
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tail_click


def text_hash(t):
    return hashlib.sha1(re.sub(r"\s+", " ", t or "").strip().encode()).hexdigest()[:10]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("game", choices=("dragonfall",))
    a = ap.parse_args()
    root = os.path.join(HERE, "..")
    data = os.path.join(root, "app", "data", a.game)
    audio = os.path.join(root, "app", "audio", a.game)
    jobs_path = os.path.join(HERE, "gen", f"bark_speaker_jobs_{a.game}.json")
    jobs = json.load(open(jobs_path))
    takes_path = os.path.join(data, "takes.json")
    takes = json.load(open(takes_path))
    bucket = takes.setdefault("_barks", {})
    imported = fixed_clicks = 0

    for job in jobs:
        mag = str(job["voiceId"])[4:]
        pattern = os.path.join(audio, "_barks", "takes", f'{job["lineKey"]}__mag{mag}__*.mp3')
        found = sorted(glob.glob(pattern), key=os.path.getmtime)
        if not found: raise SystemExit(f"missing generated audio for {job['lineKey']}")
        path = found[-1]
        if os.path.getsize(path) < 512: raise SystemExit(f"implausibly small MP3: {path}")
        probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                "-of", "default=nw=1:nk=1", path], capture_output=True, text=True)
        if probe.returncode or not probe.stdout.strip(): raise SystemExit(f"invalid MP3: {path}")

        # Same conservative de-click gate used by the lab server. Keep the original when the fixed
        # file does not measurably improve the tail.
        try:
            before = tail_click.measure(path)
            if before and before["env_db"] > -30.0:
                tmp = path + ".declick.mp3"
                ok, _ = tail_click.fix_file(path, tmp, before["audio_end_s"])
                after = tail_click.measure(tmp) if ok else None
                if after and after["env_db"] <= -30.0:
                    os.replace(tmp, path); fixed_clicks += 1
                elif os.path.exists(tmp): os.remove(tmp)
        except Exception as e:
            print(f"declick skipped for {os.path.basename(path)}: {e}", file=sys.stderr)

        rel = os.path.relpath(path, audio).replace(os.sep, "/")
        ent = bucket.setdefault(job["lineKey"], {"selected": None, "takes": []})
        rec = next((x for x in ent["takes"] if x.get("file") == rel), None)
        if rec is None:
            stamp = int(re.search(r"__(\d+)\.mp3$", path).group(1))
            rec = {"file": rel, "voiceId": job["voiceId"], "voiceName": job.get("voiceName"),
                   "stability": 0, "chars": len(job["text"]), "textHash": text_hash(job["text"]),
                   "ts": stamp, "source": "magnific-mcp"}
            ent["takes"].append(rec); imported += 1
        ent["selected"] = rel

    # The Voice Lab may be running beside this importer and also writes the take store. A fixed
    # takes.json.tmp name lets one writer rename the other's temporary file out from under it.
    # Unique same-directory temps preserve atomic replace without that collision.
    fd, tmp = tempfile.mkstemp(prefix="takes.", suffix=".tmp", dir=os.path.dirname(takes_path))
    try:
        with os.fdopen(fd, "w") as f: json.dump(takes, f, ensure_ascii=False, indent=1)
        os.replace(tmp, takes_path)
    finally:
        if os.path.exists(tmp): os.remove(tmp)
    print(f"imported {imported}/{len(jobs)} generated takes; selected all; de-clicked {fixed_clicks}")


if __name__ == "__main__":
    main()
