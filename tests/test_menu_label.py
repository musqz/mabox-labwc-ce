import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib", "mbwl-menu"))
from mbwl_menu.csvparse import parse  # noqa: E402
from mbwl_menu.window import label_text, search_hits  # noqa: E402


class LabelTextTest(unittest.TestCase):
    def test_markup_is_stripped(self):
        self.assertEqual(label_text('Main\t<span bgcolor="#333333"> <small>W</small> </span>'), "Main\t W ")
        self.assertEqual(label_text("<b>x</b>"), "x")

    def test_plain_text_stays(self):
        for t in ("plain", "A & B", "a < b", "1 <2> 3 &", ""):
            self.assertEqual(label_text(t), t, t)


class SearchTest(unittest.TestCase):
    CSV = """^tag(root)
Bar,^checkout(bar),x
Menu,^checkout(menus),x
^tag(bar)
^sep(Appearance)
Clock,^checkout(barclock),x
Border width,mbwl-bar border,x
^tag(barclock)
^sep(Format)
Time,mbwl-bar set a,x
Weekday and time,mbwl-bar set b,x
^sep(Font)
Digital,mbwl-bar set f,x
^tag(menus)
^sep(Fonts)
Clock look,menucfg clock,x
"""

    def hits(self, query):
        return [i.desc for i in search_hits(parse(self.CSV), query)]

    def test_a_label_matches(self):
        self.assertEqual(self.hits("border"), ["Border width"])

    def test_the_submenu_entry_brings_its_items(self):
        self.assertEqual(self.hits("clock"), ["Time", "Weekday and time", "Digital", "Clock look"])

    def test_a_section_title_matches(self):
        self.assertEqual(self.hits("font"), ["Digital", "Clock look"])

    def test_no_match(self):
        self.assertEqual(self.hits("zzz"), [])

    def test_searched_tags_are_skipped(self):
        self.assertEqual([i.desc for i in search_hits(parse(self.CSV), "clock", skip={"barclock"})], ["Clock look"])


if __name__ == "__main__":
    unittest.main()
