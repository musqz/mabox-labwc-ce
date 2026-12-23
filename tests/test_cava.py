import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib", "scripts"))
import mbwl_cava  # noqa: E402
import mbwl_profile  # noqa: E402

CONFIG = """[general]
bar_width = 6
bar_width = 6

[output]
reverse = 1

[color]
foreground = '#e4a667'
gradient = 1
gradient_count = 2
gradient_color_1 = '#e01e5a'
gradient_color_2 = '#fb8d24'
; theme = 'none'
"""


class CavaTest(unittest.TestCase):
    def test_a_saved_theme_in_use_reloads_cava(self):
        from unittest import mock
        path = mbwl_cava.new_theme("mine")
        mbwl_cava.set_key("theme", "'mine'")
        saves = iter([lambda: os.utime(path, ns=(1, 1)), lambda: None, lambda: None])
        clock = iter([0, 1, 2, 3, 99])
        with mock.patch.object(mbwl_cava.time, "monotonic", lambda: next(clock)), \
             mock.patch.object(mbwl_cava.time, "sleep", lambda _s: next(saves)()), \
             mock.patch.object(mbwl_cava, "reload") as reload:
            mbwl_cava.watch_theme("mine", seconds=10)
        reload.assert_called_once_with()

    def test_flip_reverses_the_theme_in_use_and_back(self):
        path = mbwl_cava.new_theme("mine")
        open(path, "w").write("[color]\ngradient = 1\ngradient_color_1 = '#111111'\ngradient_color_2 = '#222222'\ngradient_color_3 = '#333333'\n")
        mbwl_cava.set_key("theme", "'mine'")
        mbwl_cava.flip()
        self.assertEqual(mbwl_cava.theme_colors("mine"), ["#333333", "#222222", "#111111"])
        self.assertTrue(mbwl_cava.flipped())
        mbwl_cava.flip()
        self.assertEqual(mbwl_cava.theme_colors("mine"), ["#111111", "#222222", "#333333"])
        self.assertFalse(mbwl_cava.flipped())

    def test_flip_keeps_all_colors_without_a_count(self):
        six = ["#111111", "#222222", "#333333", "#444444", "#555555", "#666666"]
        with open(mbwl_cava.CAVA_CFG, "w") as f:
            f.write("[color]\ngradient = 1\n" + "".join("gradient_color_%d = '%s'\n" % (i, c) for i, c in enumerate(six, 1)))
        mbwl_cava.flip()
        self.assertEqual(mbwl_cava.stops(), six[::-1])
        mbwl_cava.edit_color("reverse", "")
        self.assertFalse(mbwl_cava.flipped())

    def test_new_and_delete_theme(self):
        path = mbwl_cava.new_theme("mine")
        self.assertEqual(len(mbwl_cava.theme_colors("mine")), 2)
        with self.assertRaises(ValueError):
            mbwl_cava.new_theme("mine")
        with self.assertRaises(ValueError):
            mbwl_cava.new_theme("../x")
        mbwl_cava.delete_theme("mine")
        self.assertFalse(os.path.exists(path))

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = self.tmp.name
        os.makedirs(os.path.join(t, "cava", "themes"))
        os.makedirs(os.path.join(t, "musbox"))
        self.old = os.environ.get("XDG_CONFIG_HOME")
        os.environ["XDG_CONFIG_HOME"] = t
        mbwl_cava.CAVA_CFG = os.path.join(t, "cava", "config")
        mbwl_cava.THEMES = os.path.join(t, "cava", "themes")
        mbwl_cava.reload = lambda: None
        mbwl_cava.restart_window = lambda: None
        with open(mbwl_cava.CAVA_CFG, "w", encoding="utf-8") as f:
            f.write(CONFIG)
        with open(os.path.join(t, "musbox", "colors.conf"), "w", encoding="utf-8") as f:
            f.write("accent=#eb1417\nfg=#cdcbcb\nborder=#591d31\n")

    def tearDown(self):
        os.environ.pop("XDG_CONFIG_HOME", None) if self.old is None else os.environ.__setitem__("XDG_CONFIG_HOME", self.old)
        self.tmp.cleanup()

    def text(self):
        return open(mbwl_cava.CAVA_CFG, encoding="utf-8").read()

    def test_set_replaces_duplicates(self):
        mbwl_cava.set_value("bar_width", "4")
        self.assertEqual(self.text().count("bar_width"), 1)
        self.assertEqual(mbwl_cava.read()["bar_width"], "4")

    def test_set_adds_a_missing_key_in_its_section(self):
        mbwl_cava.set_value("framerate", "120")
        self.assertIn("[general]\nframerate = 120", self.text())

    def test_rejects_bad_values(self):
        for key, val in (("bar_width", "0"), ("reverse", "2"), ("layer", "sideways"), ("follow_style", "x"), ("nope", "1")):
            with self.assertRaises(ValueError):
                mbwl_cava.set_value(key, val)

    def test_manual_gradient_stops(self):
        self.assertEqual(mbwl_cava.stops(), ["#e01e5a", "#fb8d24"])

    def test_follow_uses_the_profile_of_cava(self):
        mbwl_profile.save("blue", {"bg": "#000011", "bg_alt": "#000022", "fg": "#eeeeff", "accent": "#0000ff", "accent_fg": "#000000", "border": "#000044"})
        mbwl_profile.use("cava", "blue")
        mbwl_cava.set_follow(True)
        self.assertEqual(mbwl_cava.stops(), ["#0000ff", "#eeeeff"])
        mbwl_profile.use("cava", "follow")
        mbwl_cava.refresh()
        self.assertEqual(mbwl_cava.stops(), ["#eb1417", "#cdcbcb"])

    def test_follow_uses_the_desktop_colors(self):
        mbwl_cava.set_follow(True)
        self.assertTrue(mbwl_cava.following())
        self.assertEqual(mbwl_cava.stops(), ["#eb1417", "#cdcbcb"])
        mbwl_cava.set_value("follow_flip", "1")
        self.assertEqual(mbwl_cava.stops(), ["#cdcbcb", "#eb1417"])
        mbwl_cava.set_follow(False)
        self.assertFalse(mbwl_cava.following())
        self.assertEqual(mbwl_cava.stops(), ["#e01e5a", "#fb8d24"])

    def test_theme_background_is_dropped(self):
        path = os.path.join(mbwl_cava.THEMES, "dark")
        with open(path, "w", encoding="utf-8") as f:
            f.write("[color]\nbackground = '#001e26'\ngradient = 1\ngradient_color_1 = '#c45161'\n")
        mbwl_cava.set_theme("dark")
        text = open(path, encoding="utf-8").read()
        self.assertNotIn("background", text)
        self.assertIn("gradient_color_1", text)

    def test_theme_without_gradient_count(self):
        with open(os.path.join(mbwl_cava.THEMES, "pink"), "w", encoding="utf-8") as f:
            f.write("[color]\nhorizontal_gradient = 1\nhorizontal_gradient_color_1 = '#c45161'\nhorizontal_gradient_color_2 = '#434279'\n")
        mbwl_cava.set_theme("pink")
        self.assertEqual(mbwl_cava.stops(), ["#c45161", "#434279"])
        with self.assertRaises(ValueError):
            mbwl_cava.set_theme("missing")

    def test_status_defaults(self):
        st = mbwl_cava.status()
        self.assertEqual((st["height"], st["width"], st["follow"]), ("200", "60", "false"))

    def test_own_gradient_edits(self):
        mbwl_cava.edit_color("add", "")
        self.assertEqual(mbwl_cava.manual(), ["#e01e5a", "#fb8d24", "#fb8d24"])
        mbwl_cava.edit_color("3", "#112233")
        mbwl_cava.edit_color("reverse", "")
        self.assertEqual(mbwl_cava.stops(), ["#112233", "#fb8d24", "#e01e5a"])
        mbwl_cava.edit_color("1", "remove")
        self.assertEqual(mbwl_cava.stops(), ["#fb8d24", "#e01e5a"])
        with self.assertRaises(ValueError):
            mbwl_cava.edit_color("1", "remove")
        self.assertEqual(self.text().count("gradient_color_3"), 1)
        self.assertIn("; gradient_color_3", self.text())

    def test_editing_a_color_leaves_the_followed_theme(self):
        mbwl_cava.set_follow(True)
        mbwl_cava.edit_color("1", "#010203")
        self.assertFalse(mbwl_cava.following())
        self.assertEqual(mbwl_cava.stops()[0], "#010203")

    def test_choosing_a_follow_style_turns_follow_on(self):
        mbwl_cava.set_value("follow_style", "mono")
        self.assertTrue(mbwl_cava.following())
        self.assertEqual(mbwl_cava.stops(), ["#eb1417", "#eb1417"])
        mbwl_cava.set_value("follow_flip", "1")
        self.assertEqual(mbwl_cava.stops(), ["#cdcbcb", "#cdcbcb"])

    def test_odd_theme_names_are_left_out(self):
        for name in ("my, theme", "ok-theme"):
            with open(os.path.join(mbwl_cava.THEMES, name), "w", encoding="utf-8") as f:
                f.write("[color]\n")
        self.assertEqual(mbwl_cava.themes(), ["ok-theme"])

    def test_gradient_is_off_while_a_theme_is_used(self):
        self.assertEqual(mbwl_cava.status()["gradient"], "1")
        mbwl_cava.set_follow(True)
        self.assertEqual(mbwl_cava.status()["gradient"], "0")

    def test_unknown_color_source_is_an_error(self):
        with self.assertRaises(ValueError):
            mbwl_cava.edit_color("1", "typo")

    def test_solid_color(self):
        mbwl_cava.set_solid("#AABBCC")
        self.assertEqual(mbwl_cava.stops(), ["#aabbcc"])

    def test_style_and_orientation(self):
        mbwl_cava.set_value("style", "waves")
        self.assertEqual(mbwl_cava.status()["style"], "waves")
        with self.assertRaises(ValueError):
            mbwl_cava.set_value("style", "waveform")
        mbwl_cava.set_value("style", "bars")
        self.assertEqual(mbwl_cava.status()["style"], "bars")
        mbwl_cava.set_value("orientation", "horizontal")
        self.assertEqual(mbwl_cava.status()["orientation"], "horizontal")

    def test_swatch_is_a_png_of_the_color(self):
        mbwl_cava.SWATCHES = os.path.join(self.tmp.name, "sw")
        path = mbwl_cava.swatch("#ff0080")
        self.assertEqual(open(path, "rb").read(8), b"\x89PNG\r\n\x1a\n")
        self.assertEqual(path, mbwl_cava.swatch("#FF0080"))


if __name__ == "__main__":
    unittest.main()
