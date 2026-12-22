import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib", "mbwl-menu"))
from mbwl_menu.theme import contrast, mix, title_band  # noqa: E402


class TitleBandTest(unittest.TestCase):
    def test_the_title_text_reads_on_a_bright_accent(self):
        for bg, accent, fg in (("#33291f", "#df8020", "#cfcfc9"), ("#101418", "#ffff66", "#e0e0e0"), ("#eeeeee", "#204080", "#222222")):
            band, _ = title_band(bg, accent, fg)
            self.assertGreaterEqual(contrast(band, fg), 4.5)
            self.assertNotEqual(band, bg)

    def test_mix(self):
        self.assertEqual((mix("#000000", "#ffffff", 0), mix("#000000", "#ffffff", 1)), ("#000000", "#ffffff"))


if __name__ == "__main__":
    unittest.main()
