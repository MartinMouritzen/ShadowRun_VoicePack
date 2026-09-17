import json
from pathlib import Path
import unittest

from build_unread_message_variants import build


class UnreadMessageTests(unittest.TestCase):
    def test_source_narration_counts_singular_and_overflow(self):
        data = {"narrator": {"lines": [{"c": "computer", "n": 1,
            "t": "You have $(scene.numUnreadMessages) unread messages."}]}}
        row = build(data)["computer_1"]
        self.assertEqual(["unread-messages"], row["axes"])
        self.assertEqual(8, len(row["v"]))
        self.assertEqual("You have zero unread messages.", row["v"]["unread0"])
        self.assertEqual("You have one unread message.", row["v"]["unread1"])
        self.assertEqual("You have six unread messages.", row["v"]["unread6"])
        self.assertEqual("You have unread messages.", row["v"]["unreadmany"])
        with self.assertRaises(ValueError):
            build(data, {"computer_1": [{"who": "gm", "t": "part"}]})

    def test_current_hk_data_covers_both_campaigns_and_preserves_other_variants(self):
        data = Path(__file__).resolve().parents[1] / "app/data/hk"
        read = lambda name: json.loads((data / name).read_text())
        expected = build(read("characters.json"), read("line_segments.json"))
        self.assertEqual({f"{c}_{n}" for c in ("54dcfec1303031bc0a006c6f", "5601e315626632941e0014eb")
                          for n in (1, 2)}, set(expected))
        actual = read("variants.json")["segments"]
        self.assertTrue(all(actual[k] == v for k, v in expected.items()))
        self.assertTrue(any("race" in v["axes"] for v in actual.values()))


if __name__ == "__main__":
    unittest.main()
