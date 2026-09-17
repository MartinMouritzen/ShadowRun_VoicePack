#!/usr/bin/env python3
"""Audio measurements shared by the Shadowrun cleanup worker and its tests.

Adapted from the audio-cleanup skill v2.0.0 (2026-09-17).

Requires Python 3.10+ and FFmpeg/ffprobe. No Python packages or network services.
Presets are listening experiments, not AI detection or automatic restoration.
"""
import argparse
import hashlib
import html
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

VERSION = "2.0.0"
EXTENSIONS = {".wav", ".mp3", ".flac", ".ogg", ".opus", ".m4a", ".aiff", ".aif"}
PROFILES = ("voice", "music", "sfx", "none")
# FFmpeg 6.1's deesser i=0.12 is effectively bypassed. Its intensity is raised
# to the fifth power internally. m runs backwards: near 1 means LESS allowed
# attenuation. Verify isolated stages, not merely a whole-chain difference.
DEESSERS = {
    "gentle": "deesser=i=0.32:m=0.958333:f=0.6",
    "moderate": "deesser=i=0.42:m=0.916667:f=0.6",
    "strong": "deesser=i=0.55:m=0.875:f=0.6",
}
STRENGTHS = tuple(DEESSERS)
DEADLINE = None


def treatment(profile, strength="moderate"):
    index = STRENGTHS.index(strength)
    if profile == "none":
        return "anull"
    if profile == "voice":
        cut = (1.5, 2.5, 4)[index]
        shelf = (0, 1, 2)[index]
        return f"equalizer=f=3300:t=q:w=1:g=-{cut},{DEESSERS[strength]},treble=f=6500:g=-{shelf}"
    cut = (1, 2.5, 4)[index]
    shelf = ((1, 2.5, 4) if profile == "music" else (1, 3, 5))[index]
    center = 2500 if profile == "music" else 3500
    return f"equalizer=f={center}:t=q:w=1:g=-{cut},treble=f=5500:g=-{shelf}"


def band_levels(path):
    """Filtered-band RMS estimates, with overlapping filter transition regions."""
    result = {}
    for name, low, high in [("body", 100, 1500), ("presence", 2500, 5500), ("treble", 5500, 10000)]:
        filters = (f"highpass=f={low}:p=2,lowpass=f={high}:p=2,"
                   "astats=reset=0:measure_perchannel=none:measure_overall=RMS_level")
        log = run(ffmpeg_input(path) + ["-af", filters, "-f", "null", "-"]).stderr
        found = re.search(r"RMS level dB:\s*([^\s]+)", log)
        result[name] = finite(found.group(1)) if found else None
    return result


def tone_change(before, after):
    result = {}
    for name in ["presence", "treble"]:
        values = [after[name], after["body"], before[name], before["body"]]
        result[name + "_relative_to_body_db"] = None if any(v is None for v in values) else round(
            after[name] - after["body"] - before[name] + before["body"], 3)
    return result


def pcm_digest(path):
    return run(ffmpeg_input(path) + ["-c:a", "pcm_f32le", "-f", "hash", "-hash", "sha256", "-"]).stdout.strip()


def run(command):
    remaining = 60 if DEADLINE is None else min(60, DEADLINE - time.monotonic())
    if remaining <= 0:
        raise ValueError("Audio job reached its deadline; use a smaller batch.")
    result = subprocess.run(command, capture_output=True, text=True, timeout=remaining)
    if result.returncode:
        raise ValueError(f"{command[0]} failed: {result.stderr[-2400:]}")
    return result


def finite(value):
    number = float(value)
    return number if math.isfinite(number) else None


def probe(path):
    data = json.loads(run(["ffprobe", "-v", "error", "-select_streams", "a:0",
        "-show_streams", "-show_format", "-of", "json", str(path)]).stdout)
    if not data["streams"]:
        raise ValueError(f"No audio stream: {path}")
    stream = data["streams"][0]
    return {
        "codec": stream["codec_name"], "channels": stream["channels"],
        "sample_rate": int(stream["sample_rate"]),
        "duration_seconds": finite(data["format"].get("duration", stream.get("duration", "nan"))),
        "bit_rate": int(stream.get("bit_rate", 0)) or None,
    }


def ffmpeg_input(path, start=0, seconds=None):
    command = ["ffmpeg", "-hide_banner", "-nostdin", "-nostats", "-threads", "1",
               "-filter_threads", "1", "-filter_complex_threads", "1"]
    if start:
        command += ["-ss", str(start)]
    if seconds is not None:
        command += ["-t", str(seconds)]
    command += ["-i", str(path), "-map", "0:a:0", "-vn", "-sn", "-dn"]
    return command


def measure(path, start=0, seconds=None):
    info = probe(path)
    duration = info["duration_seconds"]
    if duration is None or start >= duration:
        raise ValueError(f"Unknown duration or start beyond end: {path}")
    measured_duration = min(duration - start, seconds or duration)
    filters = ("astats=metadata=0:reset=0:measure_perchannel=none:"
               "measure_overall=Peak_level+RMS_level,"
               "loudnorm=I=-23:TP=-2:LRA=7:print_format=json")
    if seconds is not None:
        filters = f"atrim=duration={seconds},asetpts=PTS-STARTPTS," + filters
    log = run(ffmpeg_input(path, start, seconds) + ["-af", filters, "-f", "null", "-"]).stderr
    match = re.search(r'\{\s*"input_i".*?\}', log, re.S)
    if not match:
        raise ValueError(f"FFmpeg did not report loudness: {path}")
    loudness = json.loads(match.group())
    def stat(label):
        found = re.search(re.escape(label) + r":\s*([^\s]+)", log)
        return finite(found.group(1)) if found else None
    info.update({
        "measured_start_seconds": start, "measured_seconds": round(measured_duration, 6),
        "integrated_lufs": finite(loudness["input_i"]),
        "true_peak_dbtp": finite(loudness["input_tp"]),
        "loudness_range_lu": finite(loudness["input_lra"]),
        "sample_peak_dbfs": stat("Peak level dB"), "rms_dbfs": stat("RMS level dB"),
    })
    # BS.1770's 400 ms blocks cannot characterize tiny one-shot effects.
    if measured_duration < 0.4:
        info["integrated_lufs"] = None
        info["loudness_range_lu"] = None
    info["notes"] = []
    if measured_duration < 3:
        info["notes"].append("Short clip: integrated loudness is limited; audition in context.")
    if info["true_peak_dbtp"] is not None and info["true_peak_dbtp"] >= 0:
        info["notes"].append("Reconstructed peak reaches/exceeds 0 dBTP; check headroom. This does not prove source clipping.")
    if info["rms_dbfs"] is None or info["rms_dbfs"] < -70:
        info["notes"].append("Silent or nearly silent; do not automatically amplify.")
    return info


def digest(path):
    sha = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            sha.update(block)
    return sha.hexdigest()


def render(source, destination, filters, sample_rate, start=0, seconds=None):
    if seconds is not None:
        filters = f"atrim=duration={seconds},asetpts=PTS-STARTPTS," + filters
    run(ffmpeg_input(source, start, seconds) + ["-n", "-af", filters, "-ar", str(sample_rate),
        "-map_metadata", "-1", "-c:a", "pcm_f32le", "-threads", "1", str(destination)])
