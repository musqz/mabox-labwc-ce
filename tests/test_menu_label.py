import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib", "mbwl-menu"))
from mbwl_menu.window import label_text  # noqa: E402


class LabelTextTest(unittest.TestCase):
    def test_markup_is_stripped(self):
        self.assertEqual(label_text('Main\t<span bgcolor="#333333"> <small>W</small> </span>'), "Main\t W ")
        self.assertEqual(label_text("<b>x</b>"), "x")

    def test_plain_text_stays(self):
        for t in ("plain", "A & B", "a < b", "1 <2> 3 &", ""):
            self.assertEqual(label_text(t), t, t)


if __name__ == "__main__":
    unittest.main()
