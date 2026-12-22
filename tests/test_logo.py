import os
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib", "scripts"))
import mbwl_logo  # noqa: E402


class LogoTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = self.tmp.name
        os.makedirs(os.path.join(t, "cfg", "square"))
        os.makedirs(os.path.join(t, "home"))
        self.old = {k: os.environ.get(k) for k in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "HOME")}
        os.environ.update(XDG_CONFIG_HOME=os.path.join(t, "cfg"), XDG_DATA_HOME=os.path.join(t, "data"), HOME=os.path.join(t, "home"))
        self.svg = os.path.join(t, "mine.svg")
        with open(self.svg, "w", encoding="utf-8") as f:
            f.write("<svg/>")

    def tearDown(self):
        for k, v in self.old.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        self.tmp.cleanup()

    def test_default_is_the_sparrow(self):
        self.assertEqual(mbwl_logo.style(), "square")
        self.assertEqual(mbwl_logo.path(), "")
        mbwl_logo.write_logo("#112233")
        self.assertEqual(mbwl_logo.path(), mbwl_logo.logo_file("square"))

    def test_custom_needs_a_file(self):
        with self.assertRaises(ValueError):
            mbwl_logo.use("custom")

    def test_add_and_remove(self):
        mbwl_logo.write_logo("#112233")
        mbwl_logo.add(self.svg)
        self.assertEqual(mbwl_logo.style(), "custom")
        self.assertEqual(open(mbwl_logo.path(), encoding="utf-8").read(), "<svg/>")
        mbwl_logo.remove()
        self.assertEqual((mbwl_logo.style(), mbwl_logo.path()), ("square", mbwl_logo.path("square")))
        self.assertEqual(mbwl_logo.status()["custom"], "false")

    def test_add_refuses_other_files(self):
        with self.assertRaises(ValueError):
            mbwl_logo.add(os.path.join(self.tmp.name, "missing.svg"))

    def test_solar_is_orange_and_square_follows_the_accent(self):
        def read(*args):
            mbwl_logo.write_logo(*args)
            out = []
            for name in ("solar", "square"):
                with open(mbwl_logo.path(name), encoding="utf-8") as f:
                    body = f.read()
                ET.fromstring(body)
                self.assertNotIn("{", body)
                out.append(body)
            return out

        solar, square = read("#010203")
        self.assertIn('stop-color="#ff2d00"', solar)
        self.assertIn('fill="#010203"', square)
        solar, square = read("#010203", "#112233", "#445566")
        self.assertIn('opacity="1"', solar)
        self.assertIn('fill="#112233" mask=', solar)
        self.assertIn('fill="#445566"', square)
        self.assertNotIn("#010203", square)

    def test_light_square_has_a_light_background(self):
        mbwl_logo.write_logo("#010203")
        mbwl_logo.use("light")
        with open(mbwl_logo.path(), encoding="utf-8") as f:
            self.assertIn('fill="#eef0f6"', f.read())

    def test_reverse_keeps_the_solar_letters_visible(self):
        mbwl_logo.write_logo("#010203", reverse=True)
        with open(mbwl_logo.path("solar"), encoding="utf-8") as f:
            self.assertIn('fill="#333333" mask=', f.read())

    def test_the_chosen_style_is_used_everywhere(self):
        mbwl_logo.write_logo("#010203")
        mbwl_logo.use("solar")
        self.assertEqual(mbwl_logo.path(), mbwl_logo.logo_file("solar"))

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
        mbwl_logo.write_logo("#112233")
        self.assertTrue(mbwl_logo.sync_conky())
        link = mbwl_logo.conky_link()
        self.assertEqual(os.path.realpath(link), os.path.realpath(mbwl_logo.path("square")))
        text = open(yellow, encoding="utf-8").read()
        self.assertEqual(text.count(link), 2)
        self.assertIn("/pics/own.png", open(mine, encoding="utf-8").read())
        self.assertFalse(mbwl_logo.sync_conky())
        mbwl_logo.add(self.svg)
        mbwl_logo.sync_conky()
        self.assertEqual(os.path.realpath(link), os.path.realpath(mbwl_logo.path()))

    def test_sync_conky_without_a_logo_does_nothing(self):
        self.assertFalse(mbwl_logo.sync_conky())
        self.assertFalse(os.path.lexists(mbwl_logo.conky_link()))


if __name__ == "__main__":
    unittest.main()
