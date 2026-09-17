import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from audit_coverage import required_keys, build_report


class FullCoverageTests(unittest.TestCase):
    def test_pack_counts_missing_files_and_unconfigured_player_cases(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            data, pack = root / "data", root / "pack"
            data.mkdir(); (pack / "clips").mkdir(parents=True)
            (data / "barks.json").write_text(json.dumps({"bark_a": {"text": "Go!"}}))
            (data / "bark_speakers.json").write_text(json.dumps({"barks": {"bark_a": {
                "classification": "dynamic", "candidates": [{"runtimeKey": "hero"}],
                "unvoicedTargets": [{"actorName": "Player character"}]}}}))
            (pack / "voicepack.json").write_text(json.dumps({"lines": {"bark_a@hero": ["clips/a.ogg"]}}))
            report = build_report(data, pack, "hk")
            self.assertEqual(0, report["packedRuntimeLines"])
            self.assertEqual(["clips/a.ogg"], report["missingAudioFiles"])
            (pack / "clips/a.ogg").write_bytes(b"fixture")
            report = build_report(data, pack, "hk")
            self.assertEqual(1, report["packedRuntimeLines"])
            self.assertEqual([], report["missingRuntimeLines"])
            self.assertFalse(report["fullyVoiced"], "Voiced NPC variants cannot hide the missing player voice")

    def test_every_surface_is_required_even_without_any_take_bucket(self):
        with tempfile.TemporaryDirectory() as folder:
            data = Path(folder)
            docs = {
                "characters.json": {"characters": [{"id": "hero", "name": "Hero", "lines": [
                    {"c": "abc", "n": 1, "t": "A $(l.race)."}]}], "unattributed": {"lines": [
                    {"c": "abc", "n": 2, "t": "Unknown speaker."},
                    {"c": "abc", "n": 3, "t": "Placeholder", "nonvoiceable": True}]}},
                "variants.json": {"segments": {"abc_1": {"v": {"elf": "An elf.", "ork": "An ork."}}}},
                "barks.json": {"bark_a": {"speaker": "Unknown", "text": "Go!"},
                               "bark_b": {"speaker": "Tutorial", "text": "Help!"}},
                "bark_speakers.json": {"barks": {"bark_a": {"classification": "dynamic",
                    "candidates": [{"runtimeKey": "hero", "actorName": "Hero"}],
                    "unvoicedTargets": [{"actorName": "Player character"}]}}},
                "inspect.json": {"insp_a": {"spoken": "A statue."}},
                "tutorials.json": {"tut_a": {"text": "How to play."}},
            }
            for name, doc in docs.items():
                (data / name).write_text(json.dumps(doc))
            needed, forbidden, excluded, unconfigured = required_keys(data)
            self.assertEqual({"abc_1#elf", "abc_1#ork", "abc_2", "bark_a@hero", "bark_b", "insp_a", "tut_a"}, set(needed))
            self.assertEqual({"abc_1", "bark_a"}, forbidden)
            self.assertEqual(["abc_3"], [x["key"] for x in excluded])
            self.assertEqual("Player character", unconfigured[0]["actorName"])


if __name__ == "__main__":
    unittest.main()
