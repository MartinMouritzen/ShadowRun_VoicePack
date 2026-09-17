"""A split must preserve user bark directions without overwriting later corrections."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


class SplitDirectionTests(unittest.TestCase):
    def test_direction_follows_qualified_audio_and_replay_preserves_user_edits(self):
        spec = importlib.util.spec_from_file_location('split_under_test', Path(__file__).with_name('apply_identity_splits.py'))
        split = importlib.util.module_from_spec(spec)
        with patch('sys.argv', ['apply_identity_splits.py', 'test']):
            spec.loader.exec_module(split)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            split.DATA = root / 'data'; split.DATA.mkdir()
            split.AUDIO = root / 'audio'; split.AUDIO.mkdir()
            split.GAME = 'test'
            split.PLAN = root / 'plan.json'
            def put(name, value):
                (split.DATA / (name + '.json')).write_text(json.dumps(value))
            base, old, new = 'bark_123', 'bark_123@guard', 'bark_123@actor1'
            split.PLAN.write_text(json.dumps({'profiles': [{
                'id': 'guard1', 'source': 'guard', 'name': 'Guard 1', 'label': 'Guard 1',
                'actorIds': ['actor1'], 'nodeKeys': [], 'barkKeys': [old], 'sourceModels': [],
                'canon': 'First guard', 'voiceReview': {'unlock': False, 'reason': 'Same cast'}
            }]}))
            put('characters', {'characters': [{'id': 'guard', 'name': 'Guard', 'lines': []}]})
            (split.AUDIO / 'old.mp3').write_bytes(b'test-audio')
            put('takes', {'_barks': {old: {'selected': 'old.mp3', 'takes': [{'file': 'old.mp3', 'voiceId': 'voice'}]}}})
            source_speakers = {'barks': {base: {'classification': 'dynamic', 'candidates': [
                {'characterId': 'guard', 'runtimeKey': 'guard', 'actorName': 'Guard'}]}}}
            put('bark_speakers', source_speakers)
            put('text_edits', {old: '[yell, quickly] Fall back!'})
            put('directed', {old: '[urgent] Fall back!'})
            put('spoken_overrides', {old: 'Fall back!'})
            split.apply()
            self.assertEqual('[yell, quickly] Fall back!', split.read(split.DATA / 'text_edits.json')[new])
            self.assertEqual('[urgent] Fall back!', split.read(split.DATA / 'directed.json')[new])
            self.assertEqual('Fall back!', split.read(split.DATA / 'spoken_overrides.json')[new])
            takes = split.read(split.DATA / 'takes.json')['_barks']
            self.assertEqual('old.mp3', takes[old]['selected'])
            self.assertEqual(b'test-audio', (split.AUDIO / takes[new]['selected']).read_bytes())
            put('text_edits', {old: '[yell, quickly] Fall back!', new: '[whisper] Fall back!'})
            # Replay after fresh extraction brings back the original candidate mapping.
            put('bark_speakers', source_speakers)
            split.apply()
            self.assertEqual('[whisper] Fall back!', split.read(split.DATA / 'text_edits.json')[new])
            self.assertEqual(takes, split.read(split.DATA / 'takes.json')['_barks'])


if __name__ == '__main__':
    unittest.main()
