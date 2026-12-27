import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import prepare_optional_narrator as prepare
import attribution_guard
import bark_casting
import voicecraft_bulk


class OptionalNarratorProjectionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.data = self.root / "games/shadowrun/app/data/hk"
        prepare.save(self.data / "characters.json", {
            "characters": [{"id": "guard", "name": "Guard", "lines": [
                {"c": "conv", "n": 0, "t": "{{GM}}He waves.{{/GM}} Stop. {{GM}}He leaves.{{/GM}}",
                 "sourceSpeaker": {"characterId": "guard"}},
                {"c": "conv", "n": 1, "t": "A machine hums."},
                {"c": "conv", "n": 2, "t": "Stay here."},
            ]}],
            "narrator": {"name": "Narrator (GM)", "lines": [
                {"c": "story", "n": 1, "t": "The night falls."},
            ]}})
        prepare.save(self.data / "line_segments.json", {"conv_0": [
            {"who": "gm", "t": "He waves."}, {"who": "char", "t": "Stop."},
            {"who": "gm", "t": "He leaves."}]})
        prepare.save(self.data / "picks.json", {"narrator": {"voiceId": "main"}, "guard": {"voiceId": "main"}})
        prepare.save(self.data / "seg_overrides.json", {"conv_1": {"voiceId": "main"}})
        prepare.save(self.data / "text_edits.json", {"conv_0~g0#f": "She waves slowly.", "bark_held": "The long hallway goes dark."})
        prepare.save(self.data / "directed.json", {"conv_0~g0": "[quietly] He waves.", "story_1": "[somber] The night falls."})
        prepare.save(self.data / "directed_prefix.json", {"narrator": "[calm] "})
        prepare.save(self.data / "variants.json", {"segments": {
            "conv_0~g0": {"v": {"m": "He waves.", "f": "She waves."}},
            "conv_0": {"v": {"m": "Stop, sir.", "f": "Stop, madam."}},
            "insp_menu": {"hashed": True, "v": {"tea": "Today's special is tea.", "cake": "Today's special is cake."}},
        }})
        prepare.save(self.data / "inspect.json", {"insp_menu": {"spoken": "Today's special is $(scene.menu)."}})
        prepare.save(self.data / "barks.json", {
            "bark_story": {"speaker": "Narrator", "text": "The door opens.\n\nThe room is empty.", "kind": "loadscreen"},
            "bark_held": {"speaker": "Narrator", "text": "A hallway stretches out.\n\nThe lights flicker.", "kind": "epilogue"},
            "bark_tutorial": {"speaker": "Tutorial", "text": "Click to move."},
            "bark_guard": {"speaker": "Guard", "text": "Stay back."},
            "bark_unresolved": {"speaker": "Narrator", "text": "Someone speaks."},
        })
        prepare.save(self.data / "bark_speakers.json", {"barks": {"bark_unresolved": {"classification": "unresolved"}}})
        prepare.save(self.root / "games/srr-hk/game.json", {"name": "Shadowrun: Hong Kong"})
        prepare.save(self.root / "games/tyranny/data/picks.json", {"narrator": {
            "voiceId": prepare.VOICE_ID, "voiceName": prepare.VOICE_NAME}})

    def projection(self):
        return prepare.build_projection(self.data, "hk")

    def test_mixed_slots_keep_original_keys_and_character_order(self):
        p = self.projection()
        b = p["runtime_bindings.json"]
        self.assertEqual(b["lines"]["conv_0#f"], ["conv_0~g0#f", None, "conv_0~g1"])
        self.assertEqual(b["sourceSlots"]["conv_0#f"][1], {"bucket": "guard", "key": "conv_0#f"})
        self.assertNotIn("conv_0", b["lines"])
        self.assertEqual([s["who"] for s in p["line_segments.json"]["conv_0"]], ["gm", "gm"])
        row = next(x for x in p["characters.json"]["characters"][0]["lines"] if x.get("c") == "conv" and x.get("n") == 0)
        self.assertNotIn("sourceSpeaker", row)
        self.assertEqual(b["lines"]["conv_1"], ["conv_1"])
        self.assertEqual(b["sourceSlots"]["conv_1"], [{"bucket": "guard", "key": "conv_1"}])
        self.assertNotIn("conv_2", b["lines"], "A character reusing the same voice is not automatically narration")

    def test_exact_variant_edits_direction_and_inspect_runtime_hashes(self):
        p = self.projection()
        values = p["variants.json"]["segments"]["conv_0~g0"]["v"]
        self.assertEqual(values["f"], "She waves slowly.")
        self.assertEqual(values["m"], "[quietly] He waves.")
        self.assertNotIn("conv_0~g0", p["directed.json"], "Do not apply direction twice to explicit variants")
        self.assertEqual(p["directed.json"]["story_1"], "[somber] The night falls.")
        runtime = "insp_" + hashlib.md5(b"Today's special is tea.").hexdigest()[:16]
        self.assertEqual(p["runtime_bindings.json"]["lines"][runtime], ["insp_menu#tea"])
        self.assertNotIn("insp_menu", p["runtime_bindings.json"]["lines"])

    def test_narration_barks_keep_beats_and_whole_script_edits_without_tutorials(self):
        p = self.projection()
        b = p["runtime_bindings.json"]
        self.assertEqual(b["lines"]["bark_story"], ["bark_story~g0", "bark_story~g1"])
        self.assertEqual(b["lines"]["bark_held"], ["bark_held"])
        self.assertIn("bark_story", b["wholeLines"])
        self.assertNotIn("bark_guard", b["lines"])
        self.assertNotIn("bark_tutorial", b["lines"])
        self.assertNotIn("bark_unresolved", b["lines"])
        self.assertEqual(p["directed.json"]["bark_held"], "The long hallway goes dark.")

    def test_profile_planner_and_generation_guards_accept_every_exact_key(self):
        prepare.prepare("hk", self.root)
        folder = self.root / "games/srr-hk-tyranny-narrator/data"
        cfg = prepare.load(folder.parent / "game.json")
        idx = voicecraft_bulk.PlanIndex(str(folder), cfg).snapshot()
        bindings = prepare.load(folder / "runtime_bindings.json")
        expected = {key for seq in bindings["lines"].values() for key in seq if key}
        self.assertEqual(set(idx.texts("narrator")), expected)
        chars = prepare.load(folder / "characters.json")
        speakers = prepare.load(folder / "bark_speakers.json")["barks"]
        audit = attribution_guard.audit(chars, config=cfg, barks={}, bark_speakers=speakers)
        casting = bark_casting.BarkCasting(chars, {}, speakers, {}, prepare.load(folder / "picks.json"))
        for key in expected:
            self.assertIsNone(attribution_guard.generation_issue(audit, "narrator", key), key)
            if key.startswith("bark_"):
                self.assertIsNone(casting.generation_issue(key, prepare.VOICE_ID), key)

    def test_refresh_preserves_optional_edits_cast_takes_and_source_files(self):
        before = prepare.source_snapshot(self.data)
        prepare.prepare("hk", self.root)
        folder = self.root / "games/srr-hk-tyranny-narrator/data"
        takes = {"narrator": {"story_1": {"selected": "first.wav", "takes": [{"file": "first.wav"}]}}}
        edits = {"story_1": "My exact preferred words."}
        picks = {"narrator": {"voiceId": "local_manual_choice"}}
        for name, value in [("takes.json", takes), ("text_edits.json", edits), ("picks.json", picks)]:
            prepare.save(folder / name, value)
        prepare.prepare("hk", self.root)
        self.assertEqual(prepare.load(folder / "takes.json"), takes)
        self.assertEqual(prepare.load(folder / "text_edits.json"), edits)
        self.assertEqual(prepare.load(folder / "picks.json"), picks)
        self.assertEqual(prepare.source_snapshot(self.data), before)
        self.assertIsNone(prepare.load(folder.parent / "game.json").get("runtimeInstallDir"))

    def test_optional_plan_applies_current_prefix_after_edits_and_refreshes(self):
        prepare.prepare("hk", self.root)
        folder = self.root / "games/srr-hk-tyranny-narrator/data"
        cfg = prepare.load(folder.parent / "game.json")
        index = voicecraft_bulk.PlanIndex(str(folder), cfg)
        self.assertEqual(index.texts("narrator")["story_1"], "[calm] [somber] The night falls.")
        prepare.save(folder / "text_edits.json", {"story_1": "My revised narration.", "conv_0~g0#f": "Her revised wave."})
        self.assertEqual(index.texts("narrator")["story_1"], "[calm] My revised narration.")
        self.assertEqual(index.texts("narrator")["conv_0~g0#f"], "[calm] Her revised wave.")
        prepare.save(folder / "directed_prefix.json", {"narrator": "[whisper] "})
        self.assertEqual(index.texts("narrator")["story_1"], "[whisper] My revised narration.")
        prepare.prepare("hk", self.root)
        self.assertEqual(prepare.load(folder / "directed_prefix.json"), {"narrator": "[whisper] "})
        ordinary = voicecraft_bulk.PlanIndex(str(folder), {"lineKeyPad": 0, "textFormat": "gm-tags"})
        self.assertEqual(ordinary.texts("narrator")["story_1"], "My revised narration.")

    def test_queue_isolated_rows_are_idempotent_and_do_not_replace_defaults(self):
        path = self.root / "lab/voicecraft/narration_queue.json"
        rows = [{"game": "tyranny", "charId": "narrator"}, {"game": "sunless-sea", "charId": "narrator"}]
        prepare.save(path, {"_doc": "keep", "campaigns": rows})
        self.assertEqual(prepare.enqueue(self.root), 3)
        self.assertEqual(prepare.enqueue(self.root), 0)
        result = prepare.load(path)
        self.assertEqual(result["_doc"], "keep")
        self.assertEqual([x["game"] for x in result["campaigns"]], ["tyranny", "srr-hk-tyranny-narrator", "srr-dragonfall-tyranny-narrator", "srr-dms-tyranny-narrator", "sunless-sea"])


if __name__ == "__main__":
    unittest.main()
