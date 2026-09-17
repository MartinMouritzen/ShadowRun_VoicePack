#!/usr/bin/env python3
"""Preserve provider audio and perform the existing end-click repair in lossless PCM."""
import argparse
import array
import json
import math
from pathlib import Path

import audio_metrics as audio
from audio_budget import cli


def repair(source, destination, segment=False):
    source, destination = Path(source), Path(destination)
    info = audio.probe(source)
    rate, channels = info['sample_rate'], info['channels']
    command = audio.ffmpeg_input(source) + ['-f', 'f32le', '-c:a', 'pcm_f32le', '-']
    import subprocess
    result = subprocess.run(command, capture_output=True, timeout=60, check=True)
    values = array.array('f'); values.frombytes(result.stdout)
    end = next((i for i in range(len(values) - 1, -1, -1) if abs(values[i]) > .0001), -1)
    if end < 0:
        return False
    end_frame = end // channels + 1
    low = max(0, end_frame - round(.001 * rate)) * channels
    level = max(abs(v) for v in values[low:end_frame * channels])
    if 20 * math.log10(max(level, 1e-12)) <= -30:
        return False
    audio_end = end_frame / rate
    fade = min(.008 if segment else .060, audio_end * .25)
    audio.render(source, destination,
                 f'afade=t=out:st={max(0, audio_end-fade):.8f}:d={fade:.8f}:curve=hsin', rate)
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--segment', action='store_true')
    args = parser.parse_args()
    print(json.dumps({'repaired': repair(args.source, args.out, args.segment)}))


if __name__ == '__main__': cli(main)
