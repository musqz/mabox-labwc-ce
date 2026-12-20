import os
import re
import sys
import unittest

root = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(root, "lib", "mbwl-menu"))
from mbwl_menu import config  # noqa: E402
from mbwl_menu.glyphs import GLYPHS  # noqa: E402


class GlyphTable(unittest.TestCase):
    def test_every_glyph_is_one_private_use_character(self):
        for name, g in GLYPHS.items():
            self.assertEqual(len(g), 1, name)
            self.assertGreaterEqual(ord(g), 0xE000, name)

    def test_settings_icons_have_a_glyph(self):
        text = open(os.path.join(root, "lists", "settings.csv"), encoding="utf-8").read()
        names = set(re.findall(r",([a-z][a-z0-9-]*)$", text, re.M))
        self.assertFalse(names - set(GLYPHS), "icon names without a glyph")


class MenuIconsSetting(unittest.TestCase):
    def test_default_is_glyph(self):
        self.assertEqual(config.load(None)["menu_icons"], "glyph")


if __name__ == "__main__":
    unittest.main()
