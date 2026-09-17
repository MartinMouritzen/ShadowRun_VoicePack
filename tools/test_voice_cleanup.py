"""Run under audio_budget for real FFmpeg integration: python3 tools/test_voice_cleanup.py."""
import copy
import contextlib
import hashlib
import io
import json
from pathlib import Path
import sys
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import audio_metrics as audio
from voice_cleanup import create, gain_for, verify_bundle
from voice_source_repair import repair
with patch.object(sys, 'argv', ['build_voicepack.py', 'hk']):
    import build_voicepack as pack


class CleanupTests(unittest.TestCase):
    def test_static_gain_preserves_target_or_reports_peak_constraint(self):
        before = {'measured_seconds': 5, 'integrated_lufs': -18, 'rms_dbfs': -20, 'true_peak_dbtp': -2}
        after = {**before, 'integrated_lufs': -21, 'true_peak_dbtp': -8}
        self.assertEqual(gain_for(before, after)['applied_db'], 3)
        after['true_peak_dbtp'] = -2
        self.assertAlmostEqual(gain_for(before, after)['shortfall_db'], 2.2)
        before['measured_seconds'] = .2
        self.assertEqual(gain_for(before, after)['metric'], 'rms_dbfs')
        before['rms_dbfs'] = None
        self.assertEqual(gain_for(before, after)['metric'], 'silence')

    def test_real_stereo_processing_is_active_and_preserves_original_timing(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); source = root / 'source.wav'; bundle = root / 'bundle'
            # Fixed, repeatable sibilant energy with independent stereo channels.
            audio.run(['ffmpeg', '-v', 'error', '-threads', '1', '-filter_threads', '1',
                       '-f', 'lavfi', '-i',
                       'aevalsrc=0.14*sin(2*PI*300*t)+0.20*sin(2*PI*7100*t)|0.12*sin(2*PI*500*t)+0.21*sin(2*PI*6500*t):s=44100:d=4',
                       '-c:a', 'pcm_f32le', str(source)])
            original_hash = audio.digest(source)
            repaired = root / 'repaired.wav'
            self.assertTrue(repair(source, repaired))
            self.assertEqual(audio.digest(source), original_hash)
            self.assertEqual(audio.probe(repaired)['duration_seconds'], 4)
            self.assertEqual(audio.probe(repaired)['channels'], 2)
            report = create(source, bundle)
            self.assertTrue(report['deesser']['changed_samples'])
            self.assertEqual(report['processed']['channels'], 2)
            self.assertEqual(report['processed']['duration_seconds'], 4)
            self.assertLessEqual(report['delivery']['true_peak_dbtp'], -1)
            self.assertLessEqual(abs(report['matching']['measured_delta_db']), .3)
            self.assertEqual(audio.digest(source), original_hash)
            self.assertEqual(create(source, bundle), report)
            take = {'file': 'bundle/processed.wav', 'processing': {
                'reportFile': 'bundle/report.json', 'sourceTakeFile': 'source.wav',
                'deliveryFile': 'bundle/delivery.ogg', 'strength': 'strong',
                'reportSha256': audio.digest(bundle / 'report.json')}}
            self.assertEqual(pack.prepared_cleanup(root, take), bundle / 'delivery.ogg')
            # Real selected take -> builder -> exact actor/variant runtime index.
            # No live takes, pack or game files are touched by this fixture.
            data, out = root / 'data', root / 'pack'
            data.mkdir(); out.mkdir()
            key = 'scene_1@woman#elf'
            for name, value in {
                'characters.json': {'characters': [{'id': 'actor', 'lines': [
                    {'c': 'scene', 'n': 1, 't': 'Hello elf.', 'runtimeActorId': 'woman'}]}]},
                'takes.json': {'actor': {key: {'selected': take['file'], 'takes': [take]}}},
                'variants.json': {'segments': {'scene_1@woman': {'v': {'elf': 'Hello elf.'}}}},
            }.items():
                (data / name).write_text(json.dumps(value))
            real_run = subprocess.run
            def run(args, **kwargs):
                if len(args) > 1 and str(args[1]).endswith('audit_attribution.py'):
                    return subprocess.CompletedProcess(args, 0, stdout='Fixture attribution verified', stderr='')
                if args and args[0] == 'ffmpeg':
                    raise AssertionError('A verified cleanup delivery must never be re-encoded')
                return real_run(args, **kwargs)
            with patch.multiple(pack, DATA=str(data), AUDIO=str(root), OUT=str(out), CLIPS=str(out / 'clips')), \
                    patch.object(pack.subprocess, 'run', run), contextlib.redirect_stdout(io.StringIO()):
                pack.main()
            manifest = json.loads((out / 'voicepack.json').read_text())['lines']
            self.assertEqual(set(manifest), {key})
            delivery_path = out / manifest[key][0]
            self.assertEqual(audio.digest(delivery_path), audio.digest(bundle / 'delivery.ogg'))
            index = (out / 'voicepack.index').read_text()
            self.assertIn(key + '\t' + manifest[key][0], index)
            (bundle / 'delivery.ogg').write_bytes(b'corrupted')
            with self.assertRaises(ValueError): pack.prepared_cleanup(root, take)


if __name__ == '__main__':
    from audio_budget import cli
    cli(lambda: unittest.main())
