import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib", "mbwl-menu"))
from mbwl_menu.csvparse import ROOT, parse, run_pipe  # noqa: E402

quiet = lambda msg: None  # noqa: E731


class ParseTest(unittest.TestCase):
    def test_item_fields(self):
        it = parse("Term,foot,utilities-terminal,/tmp,meta", warn=quiet)[ROOT][0]
        self.assertEqual((it.desc, it.cmd, it.icon, it.workdir, it.meta),
                         ("Term", "foot", "utilities-terminal", "/tmp", "meta"))

    def test_banner_and_swatch_meta(self):
        m = parse("Name,,/tmp/a.png,,banner=1\n,,,,swatch=#000000,#ffffff,#ff6b00", warn=quiet)[ROOT]
        self.assertEqual((m[0].icon, m[0].meta), ("/tmp/a.png", "banner=1"))
        self.assertEqual(m[1].meta, "swatch=#000000,#ffffff,#ff6b00")

    def test_sep_tag_checkout(self):
        m = parse("^sep(Help)\nSettings,^checkout(set),x\n^tag(set)\nA,a\n^back()", warn=quiet)
        self.assertEqual(m[ROOT][0].kind, "sep")
        self.assertEqual(m[ROOT][0].desc, "Help")
        self.assertEqual(m[ROOT][1].submenu, "set")
        self.assertEqual([i.kind for i in m["set"]], ["item", "back"])

    def test_quotes_and_commas(self):
        it = parse('Lock,"""sh -c "a,b" """,icon', warn=quiet)[ROOT][0]
        self.assertEqual(it.cmd, 'sh -c "a,b"')
        self.assertEqual(it.icon, "icon")

    def test_search(self):
        it = parse("Find online,^search(yt-dlp \"$1\")", warn=quiet)[ROOT][0]
        self.assertEqual((it.search, it.cmd), ('yt-dlp "$1"', ""))

    def test_pipe_with_argument(self):
        self.assertEqual(run_pipe("set -- 'a b'; echo \"$1,x\"")[0].desc, "a b")

    def test_term_and_pipe(self):
        m = parse('Top,^term(btop)\nDirs,"""^pipe(echo A,a)"""', warn=quiet)
        self.assertTrue(m[ROOT][0].term)
        self.assertEqual(m[ROOT][0].cmd, "btop")
        self.assertEqual(m[ROOT][1].pipe, "echo A,a")
        self.assertEqual(run_pipe("echo A,a")[0].cmd, "a")

    def test_widgets_and_comments_skipped(self):
        warns = []
        m = parse("# c\n@search,,1\nA,a", warn=warns.append)
        self.assertEqual(len(m[ROOT]), 1)
        self.assertEqual(len(warns), 1)

    def test_include(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "inc.csv"), "w") as fh:
                fh.write("^tag(x)\nB,b\n")
            m = parse(f". {d}/inc.csv\nA,a", warn=quiet)
            self.assertEqual(m["x"][0].desc, "B")
            self.assertEqual(m[ROOT][0].desc, "A")


if __name__ == "__main__":
    unittest.main()
