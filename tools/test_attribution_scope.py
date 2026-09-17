import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(__file__))

from attribution_scope import resolve_scoped_trigger


class TriggerScopeTests(unittest.TestCase):
    def test_rejects_qiu_cross_scene_regression(self):
        actor, reason = resolve_scoped_trigger(
            "a1_Docks_s1-2ndDocksDoorBypass", [("mc_a3_taipo", "inspector_qiu")])
        self.assertIsNone(actor)
        self.assertIn("cross-scene", reason)

    def test_accepts_one_actor_from_matching_scene(self):
        actor, reason = resolve_scoped_trigger(
            "MC_a3_TaiPo_s1-WarehouseDoor", [("mc_a3_taipo_s1", "qiu")])
        self.assertEqual("qiu", actor)
        self.assertEqual("scene-matched trigger", reason)

    def test_rejects_ambiguous_matching_scene(self):
        actor, reason = resolve_scoped_trigger(
            "a2_Run_s1-Conversation", [("a2_run_s1", "one"), ("a2_run_s1", "two")])
        self.assertIsNone(actor)
        self.assertIn("multiple actors", reason)


if __name__ == "__main__":
    unittest.main()
