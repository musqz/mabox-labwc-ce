import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib", "mbwl-menu"))
from mbwl_menu.csvparse import parse  # noqa: E402
from mbwl_menu.window import label_text, search_rows_grouped, search_sections, section_path  # noqa: E402


def search_hits(menus, query, skip=()):
    return [it for _, rows in search_sections(menus, query, skip) for it in rows]


class LabelTextTest(unittest.TestCase):
    def test_markup_is_stripped(self):
        self.assertEqual(label_text('Main\t<span bgcolor="#333333"> <small>W</small> </span>'), "Main\t W ")
        self.assertEqual(label_text("<b>x</b>"), "x")
        self.assertEqual(label_text("A &amp; B &lt; C"), "A & B < C")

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

    def test_short_queries_match_labels_only(self):
        self.assertEqual(self.hits("fo"), [])  # "fo" is in the Format section title, not in a label

    def test_pipe_entries_and_markup(self):
        text = """^tag(root)
<b>Recent</b> files,^pipe(list-recent),x
^tag(other)
^sep(<i>Fonts</i>)
One,cmd one,x
Two,cmd two,x
"""
        menus = parse(text)
        menus["pipe:list-recent"] = parse("^tag(root)\nFile a,open a,x\n")["root"]
        self.assertEqual([i.desc for i in search_hits(menus, "recent")], ["File a"])
        self.assertEqual([i.desc for i in search_hits(menus, "fonts")], ["One", "Two"])

    def test_a_tag_with_two_parents_is_found_by_the_first(self):
        text = self.CSV + "^tag(extra)\nMore,^checkout(menus),x\n"
        self.assertIn("Clock look", [i.desc for i in search_hits(parse(text), "clock")])
        self.assertEqual([i.desc for i in search_hits(parse(text), "more")], [])

    def test_no_match(self):
        self.assertEqual(self.hits("zzz"), [])

    def test_searched_tags_are_skipped(self):
        self.assertEqual([i.desc for i in search_hits(parse(self.CSV), "clock", skip={"barclock"})], ["Clock look"])

    def test_section_path_walks_up_without_the_root(self):
        menus = parse(self.CSV)
        self.assertEqual(section_path(menus, "barclock"), "Bar › Clock")
        self.assertEqual(section_path(menus, "menus"), "Menu")
        self.assertEqual(section_path(menus, "root"), "")

    def test_grouped_rows_put_a_head_before_each_section(self):
        rows = search_rows_grouped(parse(self.CSV), "clock")
        self.assertEqual([r.desc for r in rows],
                         ["<b>Bar › Clock</b>", "Time", "Weekday and time", "Digital", "<b>Menu</b>", "Clock look"])
        self.assertEqual([r.submenu for r in rows if "sechead=1" in r.meta], ["barclock", "menus"])

    def test_no_head_for_the_level_shown_or_for_dropped_hits(self):
        menus = parse(self.CSV)
        self.assertEqual([r.desc for r in search_rows_grouped(menus, "time", top="barclock")], ["Time", "Weekday and time"])
        drop = [i for i in menus["barclock"] if i.desc in ("Time", "Weekday and time")]
        self.assertEqual([r.desc for r in search_rows_grouped(menus, "time", drop=drop)], [])

    def test_no_head_for_the_root(self):
        text = "^tag(root)\nTerminal,term,x\n"
        self.assertEqual([r.desc for r in search_rows_grouped(parse(text), "term")], ["Terminal"])


class SwitchSearchTest(unittest.TestCase):
    def test_a_switch_on_a_submenu_row_is_found_and_leaves_its_mark_out_of_the_path(self):
        menus = parse("^tag(colors)\n◉ Slideshow,^checkout(slideshow),x,toggle-it,toggle=1\n^tag(slideshow)\n10 sec,y\n")
        self.assertEqual([it.workdir for _, rows in search_sections(menus, "slideshow") for it in rows if it.workdir], ["toggle-it"])
        self.assertEqual(section_path(menus, "slideshow"), "Slideshow")


if __name__ == "__main__":
    unittest.main()
