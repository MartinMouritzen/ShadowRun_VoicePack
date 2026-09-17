import importlib.util
import os
import sys
import unittest


PATH = os.path.join(os.path.dirname(__file__), "build_voicepack.py")
SPEC = importlib.util.spec_from_file_location("build_voicepack", PATH)
PACK = importlib.util.module_from_spec(SPEC)
_argv = sys.argv
try:
    sys.argv = [PATH]
    SPEC.loader.exec_module(PACK)
finally:
    sys.argv = _argv


class DynamicDialoguePackTests(unittest.TestCase):
    def test_selected_take_maps_to_actor_qualified_pack_key(self):
        doc = {"convo_7": {"candidates": [
            {"characterId": "duncan", "actorName": "Duncan", "runtimeKey": "duncan"},
            {"characterId": "gobbet", "actorName": "Gobbet", "runtimeKey": "gobbet"},
        ]}}
        selected = lambda cid, key: "duncan/take.mp3" if cid == "duncan" else None
        lines, reachable, partial, missing = PACK.collect_dynamic_dialogue(
            doc, {}, {}, selected, lambda path: path == "duncan/take.mp3")
        self.assertEqual({"convo_7@duncan": ["duncan/take.mp3"]}, lines)
        self.assertIn(("duncan", "convo_7@duncan"), reachable)
        self.assertIn("convo_7@gobbet", partial[0])
        self.assertEqual(0, missing)

    def test_segments_or_template_variants_fail_closed(self):
        doc = {"convo_7": {"candidates": []}}
        with self.assertRaises(ValueError):
            PACK.collect_dynamic_dialogue(doc, {"convo_7": []}, {}, lambda *_: None, lambda _: False)


if __name__ == "__main__":
    unittest.main()
