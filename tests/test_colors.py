import importlib.machinery
import importlib.util
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

tmp = tempfile.mkdtemp()
os.environ["XDG_CONFIG_HOME"] = os.path.join(tmp, "config")
path = os.path.join(os.path.dirname(__file__), "..", "lib", "scripts", "mbwl-colors")
spec = importlib.util.spec_from_loader("mbwl_colors", importlib.machinery.SourceFileLoader("mbwl_colors", path))
mc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mc)


@unittest.skipUnless(shutil.which("magick"), "needs ImageMagick")
@mock.patch.dict(os.environ, {"HOME": tmp})
class WpthumbTest(unittest.TestCase):
    def test_writes_the_wallpaper_thumbnail(self):
        img = os.path.join(tmp, "wall.png")
        subprocess.run(["magick", "-size", "800x300", "xc:red", img], check=True)
        out = os.path.join(tmp, ".config", "musbox", "wpthumb.png")
        mc.write_wpthumb(img)
        self.assertFalse(os.path.exists(out))
        os.makedirs(os.path.dirname(out))
        mc.write_wpthumb(img)
        size = subprocess.run(["magick", "identify", "-format", "%wx%h", out], capture_output=True, text=True, check=True).stdout
        self.assertEqual(size, "270x150")


class WpthumbFailureTest(unittest.TestCase):
    def test_a_failing_magick_leaves_nothing_and_does_not_raise(self):
        home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, home)
        d = os.path.join(home, ".config", "musbox")
        os.makedirs(d)
        patch = mock.patch.dict(os.environ, {"HOME": home})
        patch.start()
        self.addCleanup(patch.stop)
        for err in (FileNotFoundError(), subprocess.TimeoutExpired("magick", 20)):
            with mock.patch.object(mc.subprocess, "run", side_effect=err):
                mc.write_wpthumb("/x.png")
        self.assertEqual([f for f in os.listdir(d) if f != "wpthumb.png"], [])


class LogosTest(unittest.TestCase):
    def setUp(self):
        data = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, data)
        patch = mock.patch.dict(os.environ, {"XDG_DATA_HOME": data, "HOME": data})  # write_logos rewrites the conkies under HOME
        patch.start()
        self.addCleanup(patch.stop)

    def test_logo_foreground_background_reverse(self):
        for sec, want in (({}, ("", "", False)), ({"logo_fg": "#112233"}, ("#112233", "", False)),
                          ({"logo_bg": "#445566"}, ("", "#445566", False)), ({"logo_reverse": "true"}, ("", "", True)),
                          ({"logo_fg": "nonsense"}, ("", "", False))):
            with mock.patch.object(mc.mbwl_logo, "write_logo") as write, mock.patch.object(mc.mbwl_conf, "section", return_value=sec):
                mc.write_logos({"accent": "#46b975"})
            write.assert_called_once_with("#46b975", *want)

    def test_set_logo_saves_and_rewrites(self):
        with mock.patch.object(mc.mbwl_conf, "section", side_effect=lambda n: {"logo_reverse": "false"}), mock.patch.object(mc.mbwl_conf, "save") as save, \
                mock.patch.object(mc, "write_logos", return_value=False) as logos, mock.patch.object(mc.mbwl_conf, "refresh_bar_images") as bar, \
                mock.patch.object(mc.mbwl_conf, "restart_conky"):
            mc.set_logo(["reverse"])
            mc.set_logo(["fg", "#AABBCC".lower()])
        self.assertEqual([c.args[1] for c in save.call_args_list], [{"logo_reverse": "true"}, {"logo_reverse": "false", "logo_fg": "#aabbcc"}])
        self.assertEqual((logos.call_count, bar.call_count), (2, 2))
        with self.assertRaises(SystemExit):
            mc.set_logo(["bg", "red"])

    def test_apply_writes_the_logos_only_in_a_wayland_session(self):
        c = {"accent": "#1", "fg": "#2"}
        for display, calls in (("wayland-1", 1), ("", 0)):
            with mock.patch.dict(os.environ, {"WAYLAND_DISPLAY": display}), mock.patch.object(mc, "write_all"), mock.patch.object(mc, "write_logos") as logos, \
                    mock.patch.object(mc.subprocess, "run"), mock.patch.object(mc.mbwl_conf, "refresh_bar_images"), mock.patch.object(mc.mbwl_conf, "restart_conky"):
                mc.apply(c, "wallpaper", "/w.png", True)
            self.assertEqual(logos.call_count, calls)

    def test_the_old_swaybg_stays_until_the_new_one_has_painted(self):
        pgrep = mock.Mock(stdout="11\n12\n")
        with mock.patch.object(mc.subprocess, "run", return_value=pgrep), mock.patch.object(mc.subprocess, "Popen") as popen, \
                mock.patch.object(mc, "write_wpthumb"):
            mc.set_wall("/w.png")
        new, later = (c.args[0] for c in popen.call_args_list)
        self.assertEqual(new[:3], ["swaybg", "-i", "/w.png"])
        self.assertEqual((later[2], later[-2:]), ('sleep 1; kill "$@"', ["11", "12"]))


class NotifyStyleTest(unittest.TestCase):
    def test_rgb(self):
        self.assertEqual(mc.rgb("#192839"), "25, 40, 57")

    def test_writes_swaync_css_from_the_colors(self):
        c = {"bg": "#192839", "bg_alt": "#243952", "fg": "#c5cfd3", "accent": "#4681b9", "border": "#304d6e"}
        mc.write_notify(c)
        css = open(os.path.join(mc.CFG, "swaync", "style.css"), encoding="utf-8").read()
        self.assertIn("--noti-bg: 25, 40, 57;", css)
        self.assertIn("--border: 1px solid #4681b9;", css)


class ProfileColorsTest(unittest.TestCase):
    C = {"bg": "#101010", "bg_alt": "#202020", "fg": "#eeeeee", "accent": "#ff0000", "accent_fg": "#000000", "border": "#303030"}

    def setUp(self):
        patch = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": os.path.join(tmp, "config")})
        patch.start()
        self.addCleanup(patch.stop)

    def test_pyradio_theme_from_the_colors(self):
        with mock.patch.object(mc.shutil, "which", return_value="/usr/bin/pyradio"):
            mc.write_pyradio(self.C)
        text = open(os.path.join(tmp, "config", "pyradio", "themes", "mbcolors.pyradio-theme"), encoding="utf-8").read()
        self.assertIn("Stations    #eeeeee #101010\n", text)
        self.assertIn("Active Cursor    #000000 #ff0000\n", text)
        self.assertTrue(text.endswith("transparency        0\n"))

    def test_no_pyradio_no_theme(self):
        path = os.path.join(tmp, "config", "pyradio", "themes", "mbcolors.pyradio-theme")
        if os.path.exists(path):
            os.remove(path)
        with mock.patch.object(mc.shutil, "which", return_value=None):
            mc.write_pyradio(self.C)
        self.assertFalse(os.path.exists(path))

    def test_write_all_gives_bar_and_pyradio_their_own_profiles(self):
        mc.mbwl_profile.save("loud", self.C)
        mc.mbwl_profile.use("bar", "loud")
        self.addCleanup(mc.mbwl_profile.delete, "loud")
        desktop = {**self.C, "accent": "#00ff00"}
        with mock.patch.object(mc, "write_bar_css") as bar, mock.patch.object(mc, "write_pyradio") as pyr, \
                mock.patch.object(mc, "write_terminal") as term, mock.patch.object(mc, "write_notify"), mock.patch.object(mc, "write_lock"), \
                mock.patch.object(mc, "write_block"), mock.patch.object(mc.subprocess, "run"):
            mc.write_all(desktop, "palette:x", "")
        self.assertEqual(bar.call_args.args[0]["accent"], "#ff0000")
        self.assertEqual(pyr.call_args.args[0]["accent"], "#00ff00")
        self.assertEqual(term.call_args.args[0]["accent"], "#00ff00")


class TextCssTest(unittest.TestCase):
    C = {"bg": "#1f2a33", "bg_alt": "#2c3c49", "fg": "#bfd1d9", "accent": "#55bee7"}

    def css(self, mode, blocks=True, c=None):
        with mock.patch.object(mc.mbwl_conf, "get", side_effect=lambda s, k, d="": mode if k == "text" else d):
            return mc.text_css(c or self.C, blocks)

    def test_plain_adds_nothing(self):
        self.assertEqual(self.css("plain"), "")

    def test_accent_is_one_readable_color(self):
        colors = set(re.findall(r"color: (#\w+)", self.css("accent"))) - {self.C["fg"]}
        self.assertEqual(len(colors), 1)
        self.assertGreaterEqual(mc.contrast(colors.pop(), mc.block_color(self.C, 0.42)), 4.5)

    def test_multi_gives_modules_their_own_color(self):
        self.assertEqual(len(set(re.findall(r"color: (#\w+)", self.css("multi"))) - {self.C["fg"]}), len(mc.TEXT_HUES))

    def test_hover_and_focus_keep_the_theme_text_color(self):
        last = self.css("multi").strip().splitlines()[-1]
        for sel in ("#clock:hover", "#taskbar button:hover label", "#taskbar button.active label"):
            self.assertIn(sel, last)
        self.assertIn(self.C["fg"], last)

    def test_square_bar_text_reads_on_the_buttons_too(self):
        for color in set(re.findall(r"color: (#\w+)", self.css("accent", False))) - {self.C["fg"]}:
            self.assertGreaterEqual(mc.contrast(color, self.C["bg_alt"]), 4.5)

    def test_light_theme_gets_dark_text(self):
        light = {"bg": "#eeeeee", "bg_alt": "#dddddd", "fg": "#222222", "accent": "#3366cc"}
        for color in re.findall(r"color: (#\w+)", self.css("multi", False, light)):
            if color != light["fg"]:
                self.assertGreaterEqual(mc.contrast(color, light["bg_alt"]), 4.5)


class LookCssTest(unittest.TestCase):
    C = {"bg": "#1f2a33", "bg_alt": "#2c3c49", "fg": "#bfd1d9", "accent": "#55bee7", "border": "#3c5163"}

    def css(self, **bar):
        with mock.patch.object(mc.mbwl_conf, "section", return_value=bar):
            return mc.look_css(self.C)

    def test_nothing_set_adds_nothing(self):
        self.assertEqual(self.css(), "")

    def test_font_border_dividers_and_islands(self):
        css = self.css(font="JetBrainsMono Nerd Font", border_color="text", dividers="true", islands="true")
        for part in ('"JetBrainsMono Nerd Font"', "border-color: #bfd1d9", "border-left: 1px", ".modules-left, .modules-right"):
            self.assertIn(part, css)

    def test_a_font_with_css_in_it_is_ignored(self):
        self.assertEqual(self.css(font="x; } * { color: red"), "")

    def test_dividers_follow_the_modules_of_the_bar(self):
        with mock.patch.object(mc, "bar_modules", return_value=["image#updates", "custom/updates", "memory", "custom/hw-net", "clock"]):
            css = self.css(dividers="true")
        line = next(l for l in css.splitlines() if "border-left" in l)
        for sel in ("#image.updates", "#memory", "#clock"):
            self.assertIn(sel, line)
        for sel in ("#custom-updates", "#cpu", "#custom-hw-net"):
            self.assertNotIn(sel, line)

    def test_solid_block_colors_cover_theme_icons(self):
        css = mc.block_colors_css(self.C)
        for sel in ("#image.capture", "#image.updates", "#image.power"):
            self.assertIn(sel, css)

    def test_solid_block_colors_stay_readable(self):
        rules = re.findall(r"background-color: (#\w+); color: (#\w+)", mc.block_colors_css(self.C))
        self.assertEqual(len(rules), len(mc.TEXT_HUES) - 1)
        for back, text in rules:
            self.assertGreaterEqual(mc.contrast(back, text), 4.5)


class StyleTest(unittest.TestCase):
    COLORS = ["#101820", "#f2e9d8", "#d94f30", "#2f6f8f", "#c9a227"]

    def test_labels_have_no_comma(self):
        self.assertFalse([n for n, v in mc.STYLES.items() if "," in v["label"]])  # a comma splits the menu csv line

    def test_calm_is_the_old_behaviour(self):
        self.assertEqual(mc.derive(self.COLORS, True), mc.derive(self.COLORS, True, "calm"))

    def test_styles_change_the_saturation_of_the_accent(self):
        sat = {s: mc.hsl(mc.derive(self.COLORS, True, s)["accent"])[1] for s in mc.STYLES}
        self.assertGreater(sat["vibrant"], sat["calm"])
        self.assertLess(sat["muted"], sat["calm"])
        self.assertLessEqual(sat["muted"], 0.41)

    def test_monochrome_has_one_hue(self):
        c = mc.derive(self.COLORS, True, "monochrome")
        hues = [mc.hsl(c[k])[0] for k in ("bg", "fg", "accent")]
        self.assertLess(max(hues) - min(hues), 0.02)

    def test_palettes_ignore_the_style(self):
        self.assertEqual(mc.derive(self.COLORS, False, "vibrant"), mc.derive(self.COLORS, False))

    def test_contrast_takes_another_hue(self):
        cols = ["#101010", "#c4563b", "#3b7bc4", "#f0f0f0"]
        calm, other = mc.derive(cols, True, "calm")["accent"], mc.derive(cols, True, "contrast")["accent"]
        d = abs(mc.hsl(calm)[0] - mc.hsl(other)[0])
        self.assertGreaterEqual(min(d, 1 - d), 30 / 360)

    def test_contrast_without_another_hue_is_calm(self):
        cols = ["#101010", "#c4563b", "#f0f0f0"]
        a, b = (mc.hsl(mc.derive(cols, True, st)["accent"])[0] for st in ("contrast", "calm"))
        self.assertAlmostEqual(a, b, delta=0.01)

    def test_muted_accent_is_nearly_gray(self):
        self.assertLess(mc.hsl(mc.derive(self.COLORS, True, "muted")["accent"])[1], 0.16)

    def test_unknown_style_falls_back_to_calm(self):
        self.assertEqual(mc.derive(self.COLORS, True, "nope"), mc.derive(self.COLORS, True))

    def test_every_style_stays_readable(self):
        for s in mc.STYLES:
            c = mc.derive(self.COLORS, True, s)
            self.assertGreater(mc.contrast(c["bg"], c["fg"]), 7, s)


class StyleCommandTest(unittest.TestCase):
    def setUp(self):
        patch = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": os.path.join(tmp, "config")})
        patch.start()
        self.addCleanup(patch.stop)
        os.makedirs(mc.CFG, exist_ok=True)
        self.addCleanup(lambda: os.path.exists(os.path.join(mc.CFG, "mbwl.conf")) and os.remove(os.path.join(mc.CFG, "mbwl.conf")))

    def conf(self, source):
        open(os.path.join(mc.CFG, "colors.conf"), "w").write(f"source={source}\nwallpaper={os.path.join(tmp, 'gone.png')}\n")

    def test_a_palette_keeps_its_colors_but_the_style_is_saved(self):
        self.conf("palette:nord")
        with mock.patch.object(mc, "apply") as apply:
            mc.main(["style", "vibrant", "--no-reload"])
        apply.assert_not_called()
        self.assertEqual(mc.current_style(), "vibrant")

    def test_follow_switches_autotheming_on_and_recolors(self):
        img = os.path.join(tmp, "wall.png")
        open(img, "w").close()
        open(os.path.join(mc.CFG, "colors.conf"), "w").write(f"source=palette:nord\nwallpaper={img}\n")
        open(os.path.join(mc.CFG, "autotheme"), "w").write("off\n")
        mc.mbwl_profile.mbwl_conf.save("colorize", {"menu": "test"})
        with mock.patch.object(mc, "wall_colors", return_value=["#101010", "#808080", "#f0f0f0"]), mock.patch.object(mc, "apply") as apply:
            mc.main(["follow", "--no-reload"])
        self.assertEqual(open(os.path.join(mc.CFG, "autotheme")).read(), "on\n")
        self.assertEqual(apply.call_args.args[1:3], ("wallpaper", img))
        self.assertEqual(mc.mbwl_profile.assigned("menu"), "follow")
        self.assertEqual(mc.mbwl_profile.assigned("bar"), "follow")

    def test_follow_needs_a_wallpaper(self):
        self.conf("palette:nord")
        with self.assertRaises(SystemExit):
            mc.main(["follow", "--no-reload"])

    def test_a_missing_wallpaper_is_reported(self):
        self.conf("wallpaper")
        with mock.patch.object(mc, "autotheme_on", return_value=True), self.assertRaises(SystemExit):
            mc.main(["style", "muted", "--no-reload"])

    def test_gray_wallpaper_stays_gray(self):
        for style in mc.STYLES:
            c = mc.derive(["#101010", "#808080", "#f0f0f0"], True, style)
            self.assertTrue(all(mc.hsl(c[k])[1] < 0.02 for k in ("bg", "fg", "accent")), style)


class ClockCssTest(unittest.TestCase):
    def css(self, **bar):
        with mock.patch.object(mc.mbwl_conf, "section", lambda name: bar):
            return mc.clock_css()

    def test_no_font_no_rule(self):
        self.assertEqual(self.css(), "")
        self.assertEqual(self.css(clock_font="a;b", clock_size="x"), "")

    def test_font_and_size(self):
        css = self.css(clock_font="Digital-7", clock_size="22")
        self.assertIn('#clock { font-family: "Digital-7", "Noto Sans", Sans; font-size: 22px; }', css)
        self.assertEqual(self.css(clock_size="18").strip(), "#clock { font-size: 18px; }")


class GraphBlocksTest(unittest.TestCase):
    def test_a_graph_block_has_its_color_and_a_readable_glyph(self):
        d = os.path.join(tmp, "config", "musbox")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "hwmon.conf"), "w") as fh:
            fh.write("phwmon_netcolor=#0a1a3a\nphwmon_cpucolor=#70b433\nphwmon_iocolor=bad\n")
        css = mc.graph_css({"bg": "#1a1b26", "fg": "#c0caf5", "accent": "#7aa2f7"})
        for ident in ("cpu", "custom-hw-net", "custom-hw-io"):
            row = next(l for l in css.splitlines() if l.startswith(f"#{ident} "))
            bg, ink = row.split("background-color: ")[1].split(";")[0], row.split("color: ")[2].split(";")[0]
            self.assertGreaterEqual(mc.contrast(bg, ink), 4.5, row)
            self.assertGreaterEqual(mc.hsl(bg)[2], 0.7, row)  # pastel


class BlockContrastTest(unittest.TestCase):
    def test_blocks_are_tinted_and_keep_contrast_with_the_text(self):
        for c in ({"bg": "#1a1b26", "fg": "#c0caf5", "accent": "#7aa2f7"}, {"bg": "#f5f5f5", "fg": "#202020", "accent": "#d81b60"}):
            for t in (0.42, 0.55):
                col = mc.block_color(c, t)
                self.assertGreaterEqual(mc.contrast(col, c["fg"]), 4.5, (c, t))
                self.assertNotEqual(col, c["bg"])


if __name__ == "__main__":
    unittest.main()
