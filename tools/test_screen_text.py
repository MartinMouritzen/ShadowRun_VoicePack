import unittest

from games.shadowrun.tools import screen_text


class SpokenBodyTests(unittest.TestCase):
    def test_wire_service_header_is_not_spoken(self):
        raw = (">>>>>[from: HK NEWSWIRE: images and external links redacted.]<<<<<\n\n"
               "The bureau released its report.")
        self.assertEqual("The bureau released its report.",
                         screen_text.spoken_body(raw, screen_text.BBS))


if __name__ == "__main__":
    unittest.main()
