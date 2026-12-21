import os
import sys
import tempfile
import unittest
from unittest import mock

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

    def test_default_is_ce_and_falls_back_to_square(self):
        self.assertEqual(mbwl_logo.style(), "ce")
        self.assertEqual(mbwl_logo.path(), "")
        sq = self.icon("mabox-logo-square.svg")
        self.assertEqual(mbwl_logo.path(), sq)
        mbwl_logo.write_ce("#112233", "#445566")
        self.assertEqual(mbwl_logo.path(), mbwl_logo.ce_file())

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
        with mock.patch.object(mbwl_logo.subprocess, "run"):  # mbwl-colors is not installed in CI
            mbwl_logo.remove()
        self.assertEqual((mbwl_logo.style(), mbwl_logo.path()), ("ce", sq))
        self.assertEqual(mbwl_logo.status()["custom"], "false")

    def test_add_refuses_other_files(self):
        with self.assertRaises(ValueError):
            mbwl_logo.add(os.path.join(self.tmp.name, "missing.svg"))

    def test_ce_follows_the_colors(self):
        mbwl_logo.write_ce("#112233", "#445566")
        mbwl_logo.use("ce")
        body = open(mbwl_logo.path(), encoding="utf-8").read()
        self.assertIn('fill="#112233"', body)
        self.assertIn('fill="#445566"', body)
        self.assertNotIn("{", body)

    def test_unknown_style(self):
        with self.assertRaises(ValueError):
            mbwl_logo.use("round")


    def test_sync_conky_links_the_logo_and_rewrites_the_defaults(self):
        home = os.environ["HOME"]
        conf_dir = os.path.join(home, ".config", "conky")
        os.makedirs(conf_dir)
        yellow = os.path.join(conf_dir, "big.conkyrc")
        mine = os.path.join(conf_dir, "mine.conkyrc")
        with open(yellow, "w", encoding="utf-8") as f:
            f.write(f"template0 = [[{home}/.icons/mabox-community/mabox-logo-square-CE.svg]],\n${{image ~/.icons/mabox-logo-square.svg -s 96x96}}\n")
        with open(mine, "w", encoding="utf-8") as f:
            f.write("template0 = [[/pics/own.png]],\n")
        mbwl_logo.write_ce("#112233", "#445566")
        self.assertTrue(mbwl_logo.sync_conky())
        link = mbwl_logo.conky_link()
        self.assertEqual(os.path.realpath(link), os.path.realpath(mbwl_logo.ce_file()))
        text = open(yellow, encoding="utf-8").read()
        self.assertEqual(text.count(link), 2)
        self.assertIn("/pics/own.png", open(mine, encoding="utf-8").read())
        self.assertFalse(mbwl_logo.sync_conky())
        self.icon("mabox-logo-3d.svg")
        mbwl_logo.use("3d")
        mbwl_logo.sync_conky()
        self.assertEqual(os.path.realpath(link), os.path.realpath(mbwl_logo.path()))

    def test_sync_conky_without_a_logo_does_nothing(self):
        self.assertFalse(mbwl_logo.sync_conky())
        self.assertFalse(os.path.lexists(mbwl_logo.conky_link()))


if __name__ == "__main__":
    unittest.main()
