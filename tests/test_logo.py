import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib", "scripts"))
import mbwl_logo  # noqa: E402


class LogoTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = self.tmp.name
        os.makedirs(os.path.join(t, "cfg", "mabox-labwc-ce"))
        os.makedirs(os.path.join(t, "home", ".icons"))
        self.old = {k: os.environ.get(k) for k in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "HOME")}
        os.environ.update(XDG_CONFIG_HOME=os.path.join(t, "cfg"), XDG_DATA_HOME=os.path.join(t, "data"), HOME=os.path.join(t, "home"))
        self.svg = os.path.join(t, "mine.svg")
        with open(self.svg, "w", encoding="utf-8") as f:
            f.write("<svg/>")

    def tearDown(self):
        for k, v in self.old.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        self.tmp.cleanup()

    def icon(self, name):
        p = os.path.join(os.environ["HOME"], ".icons", name)
        open(p, "w").close()
        return p

    def test_default_is_square(self):
        self.assertEqual(mbwl_logo.style(), "square")
        self.assertEqual(mbwl_logo.path(), "")
        sq = self.icon("mabox-logo-square.svg")
        self.assertEqual(mbwl_logo.path(), sq)

    def test_style_picks_its_file(self):
        self.icon("mabox-logo-square.svg")
        cube = self.icon("mabox-logo-3d.svg")
        mbwl_logo.use("3d")
        self.assertEqual(mbwl_logo.path(), cube)

    def test_custom_needs_a_file(self):
        with self.assertRaises(ValueError):
            mbwl_logo.use("custom")

    def test_add_and_remove(self):
        sq = self.icon("mabox-logo-square.svg")
        mbwl_logo.add(self.svg)
        self.assertEqual(mbwl_logo.style(), "custom")
        self.assertEqual(open(mbwl_logo.path(), encoding="utf-8").read(), "<svg/>")
        mbwl_logo.remove()
        self.assertEqual((mbwl_logo.style(), mbwl_logo.path()), ("square", sq))
        self.assertEqual(mbwl_logo.status()["custom"], "false")

    def test_add_refuses_other_files(self):
        with self.assertRaises(ValueError):
            mbwl_logo.add(os.path.join(self.tmp.name, "missing.svg"))

    def test_unknown_style(self):
        with self.assertRaises(ValueError):
            mbwl_logo.use("round")


if __name__ == "__main__":
    unittest.main()
