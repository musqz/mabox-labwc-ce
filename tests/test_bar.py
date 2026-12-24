import importlib.machinery
import importlib.util
import json
import os
import shutil
import tempfile
import unittest
from unittest import mock

bar = None


def setUpModule():
    global bar, tmp, env
    tmp = tempfile.mkdtemp()
    env = {k: os.environ.get(k) for k in ("XDG_CONFIG_HOME", "XDG_CACHE_HOME")}
    os.environ["XDG_CONFIG_HOME"] = os.path.join(tmp, "config")
    os.environ["XDG_CACHE_HOME"] = os.path.join(tmp, "cache")
    path = os.path.join(os.path.dirname(__file__), "..", "lib", "scripts", "mbwl-bar")
    spec = importlib.util.spec_from_loader("mbwl_bar", importlib.machinery.SourceFileLoader("mbwl_bar", path))
    bar = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bar)


def tearDownModule():
    for k, v in env.items():
        os.environ.pop(k, None) if v is None else os.environ.update({k: v})
    shutil.rmtree(tmp, ignore_errors=True)


class CheckTest(unittest.TestCase):
    def test_accepts(self):
        for key, val in (("layer", "overlay"), ("task_text", "false"), ("task_width", "200"), ("music_width", "70"), ("border_width", "0"),
                         ("widget_spacing", "8"), ("clock_format", "%a %d %H:%M"), ("clock_command", "rencal --small"), ("clock_font", "Digital-7"), ("clock_font", ""), ("clock_size", "18"), ("clock_size", "")):
            self.assertEqual(bar.check(key, val), val)

    def test_rejects(self):
        for key, val in (("layer", "middle"), ("task_text", "yes"), ("task_width", "5"), ("music_width", "2"),
                         ("widget_spacing", "1.5"), ("clock_format", 'a"b'), ("clock_format", "{%H}"), ("clock_format", "<%H>"), ("clock_format", "%H & %M"), ("clock_format", ""), ("clock_command", ""), ("clock_font", 'a"b'), ("clock_size", "7"), ("clock_size", "²"), ("clock_size", "97"), ("clock_size", "big"),
                         ("autohide", "800"), ("nonsense", "1")):
            with self.assertRaises(SystemExit, msg=f"{key}={val}"):
                bar.check(key, val)

    def test_new_keys_have_defaults(self):
        for key in ("layer", "task_text", "task_width", "border_width", "widget_spacing", "clock_format"):
            self.assertIn(key, bar.DEFAULTS)

    def test_hand_edited_garbage_is_ignored(self):
        os.makedirs(bar.CFG, exist_ok=True)
        open(os.path.join(bar.CFG, "mbwl.conf"), "w").write('[bar]\nwidth = 1s\nclock_format = a"b\nedge = bottom\n')
        cfg = bar.load()
        self.assertEqual((cfg["width"], cfg["clock_format"], cfg["edge"]), ("100", "%H:%M", "bottom"))
        os.remove(os.path.join(bar.CFG, "mbwl.conf"))


class OpacityTest(unittest.TestCase):
    def tokens(self, radius, opacity, **more):
        return self.all_tokens(radius=radius, opacity=opacity, **more)["opacity"]

    def all_tokens(self, **section):
        path = os.path.join(os.path.dirname(__file__), "..", "lib", "scripts", "mbwl-colors")
        spec = importlib.util.spec_from_loader("mbwl_colors", importlib.machinery.SourceFileLoader("mbwl_colors", path))
        colors = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(colors)
        real = colors.mbwl_conf.section
        colors.mbwl_conf.section = lambda name: section
        try:
            return colors.bar_tokens()
        finally:
            colors.mbwl_conf.section = real

    def test_rounded_bar_never_fully_opaque(self):
        self.assertEqual(self.tokens("10", "1.0"), "0.99")
        self.assertEqual(self.tokens("10", "0.5"), "0.5")

    def test_bad_values_fall_back(self):
        self.assertEqual(self.tokens("10", "nan"), "0.6")
        self.assertEqual(self.tokens("10", "inf"), "0.6")
        self.assertEqual(self.tokens("10", "-1"), "0")

    def test_task_width_follows_titles(self):
        self.assertEqual(self.all_tokens(task_text="true", task_width="200", scale="1.0")["taskwidth"], "200px")
        self.assertEqual(self.all_tokens(task_text="false")["taskwidth"], "0px")

    def test_square_bar_can_be_opaque(self):
        self.assertEqual(self.tokens("0", "1.0"), "1")


class LogoTest(unittest.TestCase):
    def test_the_start_button_uses_the_themed_logo_when_there_is_one(self):
        home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, home)
        with mock.patch.dict(os.environ, {"HOME": home, "XDG_CONFIG_HOME": os.path.join(home, "cfg"), "XDG_DATA_HOME": os.path.join(home, "data")}):
            self.assertNotIn(home, bar.logo_icon())
            bar.mbwl_logo.write_logo("#112233")
            self.assertEqual(bar.logo_icon(), bar.mbwl_logo.logo_file("square"))


class WriteTest(unittest.TestCase):
    def bars(self, **more):
        bar.write(dict(bar.DEFAULTS, **{"wallpaper": "false", "icons": "theme", **more}), False)
        text = open(bar.BAR).read()
        return json.loads("".join(l for l in text.splitlines() if not l.startswith("//")))

    def test_defaults(self):
        b = self.bars()[0]
        for want in ("wlr/taskbar", "ext/workspaces", "tray", "clock"):
            self.assertIn(want, b["modules-left"] + b["modules-right"])
        self.assertEqual((b["layer"], b["position"], b["height"], b["margin"]), ("top", "top", 30, "0 0 0 0"))
        self.assertEqual(b["clock"]["format"], "{:%H:%M}")
        self.assertNotIn("calendar", b["clock"])  # the hover shows the date only; a click opens the calendar
        self.assertEqual(b["clock"]["tooltip-format"], "{:%A %x}")
        self.assertEqual(b["clock"]["on-click"], "mbwl-cal")
        self.assertEqual(self.bars(clock_command="rencal --small")[0]["clock"]["on-click"], "rencal --small")
        self.assertEqual(b["wlr/taskbar"]["format"], "{icon} {title}")
        self.assertTrue(b["wlr/taskbar"]["truncate"])

    def test_workspace_edit_button(self):
        b = self.bars()[0]
        self.assertEqual((b["custom/wsedit"]["on-click"], b["custom/wsedit"]["on-click-right"]), ("mbwl-workspaces add", "mbwl-workspaces remove"))
        self.assertLess(b["modules-left"].index("ext/workspaces"), b["modules-left"].index("custom/wsedit"))
        self.assertNotIn("custom/wsedit", self.bars(pager="false")[0]["modules-left"])

    def test_own_clock_format_from_the_dialog(self):
        res = mock.Mock(stdout="%a %H:%M:%S\n")
        with mock.patch.object(bar.subprocess, "run", return_value=res):
            bar.main(["ask", "clock_format", "--no-reload"])
        self.assertEqual(bar.load()["clock_format"], "%a %H:%M:%S")
        with mock.patch.object(bar.subprocess, "run", return_value=mock.Mock(stdout="\n")):
            bar.main(["ask", "clock_format", "--no-reload"])  # a closed dialog changes nothing
        self.assertEqual(bar.load()["clock_format"], "%a %H:%M:%S")
        with mock.patch.object(bar.subprocess, "run", return_value=mock.Mock(stdout='a"b\n')) as run:
            bar.main(["ask", "clock_format", "--no-reload"])  # a bad format is shown in a dialog, not lost
        self.assertIn("--image=dialog-error", run.call_args.args[0])
        self.assertEqual(bar.load()["clock_format"], "%a %H:%M:%S")

    def test_clock_fonts_list(self):
        import io
        from contextlib import redirect_stdout
        with mock.patch.object(bar.mbwl_conf, "font_families", return_value=["Digital-7", "Noto Sans"]), redirect_stdout(io.StringIO()) as out:
            bar.main(["--fonts"])
        lines = out.getvalue().splitlines()
        self.assertEqual(len(lines), 3)
        self.assertIn("mbwl-bar set clock_font='Digital-7'", lines[1])
        self.assertTrue(lines[0].startswith("◉ Bar font") and lines[1].startswith("○ Digital-7"))
        self.assertTrue(all(l.count(",") == 2 for l in lines))  # a comma would split the menu line

    def test_pager_label_restarts_waybar(self):
        with mock.patch.object(bar, "restart") as restart, mock.patch.dict(os.environ, {"WAYLAND_DISPLAY": "wayland-test"}):
            bar.main(["set", "pager_label=dot"])
            bar.main(["set", "opacity=0.9", "--no-reload"])
            bar.main(["restart"])
        self.assertEqual(restart.call_count, 2)

    def test_pager_label(self):
        self.assertEqual(self.bars(pager_label="name")[0]["ext/workspaces"]["format"], "{name}")
        dots = self.bars(pager_label="dot")[0]["ext/workspaces"]
        self.assertEqual((dots["format"], dots["format-icons"]["active"]), ("{icon}", "●"))
        self.assertTrue(dots["sort-by-id"])
        nd = self.bars(pager_label="numdot")[0]["ext/workspaces"]
        self.assertEqual((nd["format"], nd["format-icons"]["active"]), ("{name} {icon}", "◉"))
        self.assertEqual(self.bars(pager_label="icon")[0]["ext/workspaces"]["format"], "{name}")  # no rc.xml: fall back to the names
        os.makedirs(bar.CFG, exist_ok=True)
        open(os.path.join(bar.CFG, "rc.xml"), "w").write("<desktops>\n<names>\n<name>1</name>\n<name>Web</name>\n</names>\n</desktops>\n")
        icons = self.bars(pager_label="icon")[0]["ext/workspaces"]
        self.assertEqual((icons["format"], icons["format-icons"]["Web"], icons["format-icons"]["default"]), ("{icon}", "❷", "○"))
        with self.assertRaises(SystemExit):
            bar.check("pager_label", "number")

    def test_task_text_and_layer(self):
        b = self.bars(task_text="false", layer="background", clock_format="%a")[0]
        self.assertEqual(b["wlr/taskbar"]["format"], "{icon}")
        self.assertNotIn("truncate", b["wlr/taskbar"])
        self.assertEqual(b["layer"], "bottom")
        self.assertEqual(b["clock"]["format"], "{:%a}")

    def test_the_wallpaper_button_sits_right_of_the_logo(self):
        with mock.patch.object(bar, "launcher_modules", return_value={"image#launcher0": {"path": "/x.png"}}), \
                mock.patch.object(bar, "icon_is_current", return_value=True), mock.patch.object(bar, "logo_icon", return_value=__file__):
            left = self.bars(wallpaper="true", launchers="true")[0]["modules-left"]
        self.assertEqual(left[:3], ["image#startmenu", "image#wallpaper", "image#launcher0"])

    def test_toggles(self):
        b = self.bars(tray="false", taskbar="false", pager="false")[0]
        self.assertFalse({"tray", "wlr/taskbar", "ext/workspaces"} & set(b["modules-left"] + b["modules-right"]))

    def test_one_style_at_a_time(self):
        off = dict.fromkeys(bar.STYLES, "false")
        for start, click, want in (({"blocks": "true"}, "capsules", ["capsules"]),
                                   ({"capsules": "true"}, "capsules", []),
                                   (dict.fromkeys(bar.STYLES, "true"), "islands", ["islands"])):
            with mock.patch.object(bar, "load", return_value=dict(bar.DEFAULTS, **{**off, **start})), \
                    mock.patch.object(bar, "write") as write:
                bar.main([click, "toggle"])
            cfg = write.call_args.args[0]
            self.assertEqual([k for k in bar.STYLES if cfg[k] == "true"], want)

    def test_volume_module(self):
        b = self.bars()[0]
        v = b["wireplumber"]
        self.assertIn("wireplumber", b["modules-right"])
        self.assertEqual((v["on-scroll-up"], v["on-scroll-down"], v["on-click-middle"]), ("mbwl-volume up", "mbwl-volume down", "mbwl-volume mute"))
        self.assertIn("mbwl-music menu", v["on-click"])
        self.assertNotIn("wireplumber", self.bars(volume="false")[0])

    def test_music_button(self):
        self.assertNotIn("custom/music", self.bars()[0])
        m = self.bars(music="true")[0]["custom/music"]
        self.assertEqual(m["exec"], "mbwl-music bar")
        self.assertIn("mbwl-music menu", m["on-click-right"])
        self.assertEqual(self.bars(music="true")[0]["modules-right"][0], "custom/music")
        self.assertEqual(m["max-length"], 40)
        self.assertNotIn("custom/musictime", self.bars(music="true")[0])
        b = self.bars(music="true", music_time="true")[0]
        self.assertEqual(b["custom/musictime"]["exec"], "mbwl-music time")
        self.assertEqual(b["modules-right"][:2], ["custom/music", "custom/musictime"])
        self.assertEqual(self.bars(music="true", music_width="70")[0]["custom/music"]["max-length"], 70)

    def test_capture_button(self):
        b = self.bars()[0]
        self.assertIn("custom/capture", b["modules-right"])
        c = b["custom/capture"]
        self.assertEqual(c["exec"], "mbwl-capture status")
        self.assertEqual(c["on-click"], "mbwl-capture click")
        self.assertEqual(c["on-click-right"], "mbwl-capture click right")
        self.assertEqual(c["on-click-middle"], "mbwl-capture click middle")
        self.assertNotIn("custom/capture", self.bars(capture="false")[0])

    def test_caffeine(self):
        with mock.patch.object(bar, "CAFFEINE", "/nonexistent"):  # not the flag of the running session
            self.assertIn("idle_inhibitor", self.bars()[0]["modules-right"])
            self.assertNotIn("idle_inhibitor", self.bars(caffeine="false")[0])

    def test_caffeine_survives_a_new_waybar(self):
        with tempfile.TemporaryDirectory() as d:
            flag = os.path.join(d, "on")
            with mock.patch.object(bar, "CAFFEINE", flag):
                self.assertFalse(self.bars()[0]["idle_inhibitor"]["start-activated"])
                open(flag, "w").close()
                self.assertTrue(self.bars()[0]["idle_inhibitor"]["start-activated"])

    def test_updates_button(self):
        b = self.bars()[0]
        self.assertIn("custom/updates", b["modules-right"])
        u = b["custom/updates"]
        self.assertEqual(u["exec"], "mbwl-updates bar")
        self.assertIn("mbwl-updates --menu bar", u["on-click"])
        self.assertNotIn("custom/updates", self.bars(updates="false")[0])

    def test_glyph_buttons(self):
        with mock.patch.object(bar, "glyphs_available", return_value=True):
            b = self.bars(icons="glyph")[0]
        for name in ("custom/captureicon", "custom/updates", "custom/power"):
            self.assertIn(name, b["modules-right"])
        self.assertEqual(b["custom/updates"]["exec"], "mbwl-updates bar glyph")
        for name in ("image#capture", "image#updates", "image#power"):
            self.assertNotIn(name, b)
        self.assertEqual(b["custom/power"]["format"], "\U000F0425")
        self.assertEqual(b["custom/power"]["on-click"], "mbwl-exit")
        self.assertEqual(b["custom/captureicon"]["on-click"], "mbwl-capture click")
        self.assertEqual(b["custom/captureicon"]["exec"], "mbwl-capture status glyph")
        self.assertNotIn("custom/capture", b)

    def test_theme_buttons_and_missing_font(self):
        with mock.patch.object(bar, "glyphs_available", return_value=True):
            b = self.bars(icons="theme")[0]
        self.assertNotIn("custom/power", b)
        with mock.patch.object(bar, "glyphs_available", return_value=False):
            b2 = self.bars(icons="glyph")[0]
        self.assertNotIn("custom/captureicon", b2)

    def test_tray_icon_size(self):
        self.assertEqual(self.bars(tray_icon_size="28")[0]["tray"]["icon-size"], 28)

    def test_tray_icons_follow_the_solar_theme(self):
        with mock.patch.object(bar, "icon_file", side_effect=lambda name, size: "" if name == "com.stremio.Stremio" else name):
            with mock.patch.object(bar, "theme_name", return_value="BeautySolar"):
                icons = self.bars()[0]["tray"]["icons"]
            with mock.patch.object(bar, "theme_name", return_value="Papirus"):
                self.assertNotIn("icons", self.bars()[0]["tray"])
        self.assertEqual(icons["Enpass"], "enpass")
        self.assertNotIn("com.stremio.Stremio", icons)

    def test_hidden_tray_icons(self):
        self.assertEqual(self.bars(tray_hidden="Vorta")[0]["tray"]["icons"]["Vorta"], False)
        with mock.patch.object(bar, "tray_items", return_value=["nm-applet", "Vorta", "bad,id"]):
            menu = bar.tray_menu(dict(bar.DEFAULTS, tray_hidden="Vorta,caffeine")).splitlines()
        self.assertEqual([line.split(",")[0] for line in menu], ["○ caffeine", "◉ nm-applet", "○ Vorta"])
        with self.assertRaises(SystemExit):
            bar.check("tray_hidden", "a*")

    def test_wallpaper_size(self):
        size = lambda **kw: self.bars(wallpaper="true", **kw)[0]["image#wallpaper"]["size"]
        self.assertEqual(size(thickness="34"), 58)
        self.assertEqual(size(thickness="34", capsules="true", blocks="false"), 44)
        self.assertEqual(size(thickness="50"), 85)
        self.assertEqual(size(thickness="34", wallpaper_size="30"), 30)
        self.assertEqual(size(thickness="34", wallpaper_size="88"), 58)

    def test_wallpaper_size_values(self):
        self.assertEqual(bar.check("wallpaper_size", "auto"), "auto")
        for key, val in (("wallpaper_size", "10"), ("wallpaper_size", "100"), ("wallpaper_size", "abc"), ("thickness", "auto")):
            with self.assertRaises(SystemExit):
                bar.check(key, val)

    def test_wallpaper_border_values(self):
        self.assertEqual(bar.check("wallpaper_border", "bluegrey"), "bluegrey")
        for val in ("black", "red", ""):
            with self.assertRaises(SystemExit):
                bar.check("wallpaper_border", val)

    def test_floating_set_and_old_flat_config(self):
        self.assertEqual(bar.check("floating", "false"), "false")
        os.makedirs(bar.CFG, exist_ok=True)
        open(os.path.join(bar.CFG, "mbwl.conf"), "w").write("[bar]\nwidth = 100\nmargin = 0\n")
        self.assertEqual(bar.load()["floating"], "false")

    def test_floating_toggle_restores_a_gap(self):
        cfg = dict(bar.DEFAULTS, margin="0", floating="false")
        with mock.patch.object(bar, "load", return_value=cfg), mock.patch.object(bar, "write") as write:
            bar.main(["floating", "toggle"])
        self.assertEqual((write.call_args[0][0]["floating"], write.call_args[0][0]["margin"]), ("true", "4"))

    def test_width_per_screen(self):
        old = bar.screens
        bar.screens = lambda: [("A-1", 1920), ("B-2", 2560)]
        self.addCleanup(setattr, bar, "screens", old)
        self.assertEqual([(b["output"], b["width"]) for b in self.bars(width="50")], [("A-1", 960), ("B-2", 1280)])
        flat = self.bars(width="70", floating="false")[0]
        self.assertEqual(flat["margin"], "0 0 0 0")
        full = self.bars(width="100", margin="6", floating="true", edge="bottom")
        self.assertNotIn("width", full[0])
        self.assertEqual(full[0]["margin"], "0 6 6 6")
        self.assertEqual([b["output"] for b in self.bars(output="B-2")], ["B-2"])


if __name__ == "__main__":
    unittest.main()
