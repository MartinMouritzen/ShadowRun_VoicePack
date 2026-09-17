import copy
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bark_attribution import apply_reviews, bark_key_issue


DATA = Path(__file__).resolve().parents[1] / "app/data/hk"


class BarkAttributionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reviews = json.loads((DATA / "bark_attribution_reviews.json").read_text())
        cls.raw = {k: {"text": r["text"], "speaker": "Unknown"}
                   for k, r in cls.reviews["barks"].items()}
        cls.barks, cls.speakers = apply_reviews(cls.raw, {}, cls.reviews)

    def test_every_original_unknown_has_a_review_and_overlay_is_idempotent(self):
        self.assertEqual(86, len(self.reviews["barks"]))
        self.assertEqual((self.barks, self.speakers),
                         apply_reviews(self.barks, self.speakers, self.reviews))
        self.assertTrue(all(b["speaker"] == "Unknown" for b in self.raw.values()))

    def test_changed_source_invalidates_review(self):
        changed = copy.deepcopy(self.raw)
        changed["bark_bd452c22d5791272"]["text"] = "Different source words."
        with self.assertRaisesRegex(ValueError, "Stale bark attribution"):
            apply_reviews(changed, {}, self.reviews)

    def test_qi_is_gaichu_or_gobbet_with_player_case_documented(self):
        key = "bark_bd452c22d5791272"
        info = self.speakers[key]
        self.assertEqual({"gaichu", "gobbet"}, {c["runtimeKey"] for c in info["candidates"]})
        self.assertEqual("Player character", info["unvoicedTargets"][0]["actorName"])
        self.assertIsNone(bark_key_issue(key + "@gaichu", self.barks, self.speakers))
        self.assertIsNone(bark_key_issue(key + "@gobbet", self.barks, self.speakers))
        self.assertIsNotNone(bark_key_issue(key, self.barks, self.speakers))
        self.assertIsNotNone(bark_key_issue(key + "@duncan", self.barks, self.speakers))

    def test_shared_text_keeps_both_real_speakers(self):
        key = "bark_6d63da263de6d791"
        self.assertEqual({"gobbet", "tsangguard"},
                         {c["runtimeKey"] for c in self.speakers[key]["candidates"]})
        self.assertIsNotNone(bark_key_issue(key + "~g0", self.barks, self.speakers))

    def test_notifications_belong_to_tutorial_and_remain_voiceable(self):
        for key in ("bark_8b10bad775369887", "bark_b5fd8b32d5540927", "bark_2240732e9011ae8a"):
            self.assertIsNone(bark_key_issue(key, self.barks, self.speakers))
            self.assertEqual("Tutorial", self.barks[key]["speaker"])
            self.assertEqual("bark:Tutorial", self.barks[key]["characterId"])

    def test_exclusions_are_not_cast_members_and_cannot_enter_pack(self):
        for key in ("bark_119658e6d99b7e40", "bark_5cedec612e6df2a8",
                    "bark_5d4f21bd572dc24a", "bark_7e85a094aa581ea8"):
            self.assertIsNotNone(bark_key_issue(key, self.barks, self.speakers))
            self.assertIsNone(self.barks[key]["speaker"])
            self.assertNotIn("characterId", self.barks[key])
            self.assertTrue(self.speakers[key]["exclusionKind"])
        self.assertIsNotNone(bark_key_issue("bark_f75f77dbd768222e", self.barks, self.speakers))

    def test_saved_extraction_matches_durable_reviews(self):
        saved_barks = json.loads((DATA / "barks.json").read_text())
        saved_speakers = json.loads((DATA / "bark_speakers.json").read_text())["barks"]
        reapplied = apply_reviews(saved_barks, saved_speakers, self.reviews)
        self.assertEqual((saved_barks, saved_speakers), reapplied)

    def test_fixed_source_tag_resolves_existing_character(self):
        self.assertEqual("name_gaichu", self.barks["bark_3e2f2069baca0bb0"]["characterId"])
        self.assertEqual("name_is0bel", self.barks["bark_16b6fd4a9b185204"]["characterId"])


if __name__ == "__main__":
    unittest.main()
