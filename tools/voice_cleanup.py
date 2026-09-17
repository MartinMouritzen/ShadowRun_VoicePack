#!/usr/bin/env python3
"""Preserve source takes and render measured, reversible speech cleanup variants.

Each immutable bundle holds an original float WAV, cleaned float WAV, verified
Vorbis delivery file and provenance. No take selection or game installation here.
"""
import argparse
import json
import math
from pathlib import Path
import shutil
import tempfile
import time

import audio_metrics as audio
from audio_budget import cli, quota

REVISION = 'voice-cleanup-1'
STRENGTHS = ('moderate', 'strong')
CEILING = -1.0


def gain_for(before, after, ceiling=CEILING):
    metric = ('integrated_lufs' if before['measured_seconds'] >= 3 and
              before['integrated_lufs'] is not None and after['integrated_lufs'] is not None
              else 'rms_dbfs')
    if any(m['rms_dbfs'] is None or m['rms_dbfs'] < -70 for m in (before, after)):
        return {'metric': 'silence', 'requested_db': 0, 'applied_db': 0, 'shortfall_db': 0}
    if after['true_peak_dbtp'] is None:
        raise ValueError('Cannot establish true-peak headroom')
    requested = before[metric] - after[metric]
    applied = min(requested, ceiling - .2 - after['true_peak_dbtp'], 6.0)
    return {'metric': metric, 'requested_db': requested, 'applied_db': applied,
            'shortfall_db': max(0, requested - applied)}


def verify_bundle(folder, source=None):
    folder = Path(folder)
    report = json.loads((folder / 'report.json').read_text())
    if report.get('revision') != REVISION:
        raise ValueError('Unsupported cleanup version; render a fresh variant')
    for name, expected in report['hashes'].items():
        if name not in ('original.wav', 'processed.wav', 'delivery.ogg', 'matched-original.wav'):
            raise ValueError('Invalid cleanup bundle member')
        if audio.digest(folder / name) != expected:
            raise ValueError(f'Cleanup file changed: {name}')
    if source is not None and audio.digest(Path(source)) != report['source_sha256']:
        raise ValueError('Cleanup source changed; render a fresh variant')
    if report['delivery']['true_peak_dbtp'] is not None and report['delivery']['true_peak_dbtp'] > report['ceiling_dbtp']:
        raise ValueError('Delivery exceeds the declared true-peak ceiling')
    return report


def create(source, folder, strength='strong', ceiling=CEILING):
    source, folder = Path(source).resolve(), Path(folder).resolve()
    if strength not in STRENGTHS or not math.isfinite(ceiling) or not -6 <= ceiling <= -0.5:
        raise ValueError('Use moderate/strong and a peak ceiling between -6 and -0.5 dBTP')
    if folder.exists():
        report = verify_bundle(folder, source)
        if report['strength'] != strength or report['ceiling_dbtp'] != ceiling:
            raise ValueError('Existing bundle uses different settings')
        return report
    source_hash = audio.digest(source)
    audio.DEADLINE = time.monotonic() + 110
    info = audio.probe(source)
    if info['channels'] not in (1, 2) or info['sample_rate'] < 22050:
        raise ValueError('Cleanup supports mono/stereo speech at 22050 Hz or higher')
    folder.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.cleanup-', dir=folder.parent) as tmp:
        tmp = Path(tmp)
        original, treated = tmp / 'original.wav', tmp / 'unmatched.wav'
        rate = info['sample_rate']
        audio.render(source, original, 'anull', rate)
        audio.render(original, treated, audio.treatment('voice', strength), rate)
        before, after = audio.measure(original), audio.measure(treated)
        matching = gain_for(before, after, ceiling)
        # Isolate the de-esser. EQ must never conceal an inactive stage.
        isolated = tmp / 'deesser.wav'
        audio.render(original, isolated, audio.DEESSERS[strength], rate)
        deessing = {'filter': audio.DEESSERS[strength],
                    'changed_samples': audio.pcm_digest(original) != audio.pcm_digest(isolated),
                    'before_bands': audio.band_levels(original),
                    'after_bands': audio.band_levels(isolated)}
        deessing['tone_change'] = audio.tone_change(deessing['before_bands'], deessing['after_bands'])
        processed, delivery = tmp / 'processed.wav', tmp / 'delivery.ogg'
        for attempt in range(4):
            processed.unlink(missing_ok=True)
            delivery.unlink(missing_ok=True)
            audio.render(treated, processed, f"volume={matching['applied_db']:.8f}dB:precision=double", rate)
            audio.run(audio.ffmpeg_input(processed) + ['-n', '-c:a', 'libvorbis', '-q:a', '8',
                      '-threads', '1', '-map_metadata', '-1', str(delivery)])
            final, encoded = audio.measure(processed), audio.measure(delivery)
            peaks = [m['true_peak_dbtp'] for m in (final, encoded) if m['true_peak_dbtp'] is not None]
            if not peaks or max(peaks) <= ceiling:
                break
            matching['applied_db'] -= max(peaks) - ceiling + .2
        else:
            raise ValueError('Unable to meet encoded true-peak headroom with constant gain')
        for item in (final, encoded):
            if item['channels'] != before['channels'] or item['sample_rate'] != rate:
                raise ValueError('Cleanup changed channel count or sample rate')
            if abs(item['duration_seconds'] - before['duration_seconds']) > 1.01 / rate:
                raise ValueError('Cleanup changed timing')
        matching['shortfall_db'] = max(0, matching['requested_db'] - matching['applied_db'])
        metric = matching['metric']
        matching['measured_delta_db'] = None if metric == 'silence' else final[metric] - before[metric]
        matching['delivery_delta_db'] = None if metric == 'silence' else encoded[metric] - before[metric]
        if metric != 'silence' and abs(final[metric] - before[metric] + matching['shortfall_db']) > .3:
            raise ValueError('Loudness restoration differs from the intended constant gain by more than 0.3 dB')
        # Keep A at its actual original volume. Supply a separate matched control if
        # headroom requires D to be quieter, so listening need not confuse tone/level.
        reference_gain = 0 if metric == 'silence' else final[metric] - before[metric]
        audio.render(original, tmp / 'matched-original.wav',
                     f'volume={reference_gain:.8f}dB:precision=double', rate)
        if source_hash != audio.digest(source):
            raise ValueError('Source changed during processing')
        report = {'revision': REVISION, 'source_sha256': source_hash,
                  'source_format': info, 'strength': strength,
                  'filter_chain': audio.treatment('voice', strength), 'ceiling_dbtp': ceiling,
                  'before': before, 'unmatched_after': after, 'processed': final,
                  'delivery': encoded, 'matching': matching, 'deesser': deessing,
                  'ffmpeg': audio.run(['ffmpeg', '-version']).stdout.splitlines()[0],
                  'cpu_quota_cores': quota(), 'hashes': {name: audio.digest(tmp / name) for name in
                      ('original.wav', 'processed.wav', 'delivery.ogg', 'matched-original.wav')}}
        (tmp / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
        treated.unlink(); isolated.unlink()
        tmp.rename(folder)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--out', type=Path)
    parser.add_argument('--measure-only', action='store_true')
    parser.add_argument('--strength', choices=STRENGTHS, default='strong')
    parser.add_argument('--ceiling', type=float, default=CEILING)
    args = parser.parse_args()
    if args.measure_only:
        print(json.dumps(audio.measure(args.source)))
        return
    if args.out is None:
        parser.error('--out is required for cleanup rendering')
    print(json.dumps(create(args.source, args.out, args.strength, args.ceiling)))


if __name__ == '__main__':
    cli(main)
