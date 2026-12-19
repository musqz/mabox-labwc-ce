import importlib.machinery
import importlib.util
import os
import shutil
import tempfile
import unittest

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
    bar.TEMPLATES = [os.path.join(os.path.dirname(__file__), "..", "configs", "mabox-labwc-ce", "sfwbar", "mabox.config.in")]  # not the installed one


def tearDownModule():
    for k, v in env.items():
        os.environ.pop(k, None) if v is None else os.environ.update({k: v})
    shutil.rmtree(tmp, ignore_errors=True)


class CheckTest(unittest.TestCase):
    def test_accepts(self):
        for key, val in (("layer", "overlay"), ("task_text", "false"), ("task_width", "200"), ("border_width", "0"),
                         ("widget_spacing", "8"), ("autohide", "800"), ("icon_theme", "Papirus-Dark"), ("icon_theme", ""),
                         ("clock_format", "%a %d %H:%M")):
            self.assertEqual(bar.check(key, val), val)

    def test_rejects(self):
        for key, val in (("layer", "middle"), ("task_text", "yes"), ("task_width", "5"), ("autohide", "-1"),
                         ("widget_spacing", "1.5"), ("icon_theme", "a b"), ("clock_format", 'a"b'), ("clock_format", ""),
                         ("nonsense", "1")):
            with self.assertRaises(SystemExit, msg=f"{key}={val}"):
                bar.check(key, val)

    def test_new_keys_have_defaults(self):
        for key in ("layer", "task_text", "task_width", "border_width", "widget_spacing", "clock_format", "icon_theme", "autohide"):
            self.assertIn(key, bar.DEFAULTS)

    def test_hand_edited_garbage_is_ignored(self):
        os.makedirs(bar.CFG, exist_ok=True)
        open(os.path.join(bar.CFG, "mbwl.conf"), "w").write('[bar]\nautohide = 1s\nclock_format = a"b\nedge = bottom\n')
        cfg = bar.load()
        self.assertEqual((cfg["autohide"], cfg["clock_format"], cfg["edge"]), ("0", "%H:%M", "bottom"))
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
        self.assertEqual(self.tokens("10", "nan"), "0.85")
        self.assertEqual(self.tokens("10", "inf"), "0.85")
        self.assertEqual(self.tokens("10", "-1"), "0")

    def test_tray_tokens(self):
        t = self.all_tokens(tray_icon_size="28", thickness="34", tray_rows="2")
        self.assertEqual((t["trayicon"], t["trayheight"]), ("28px", "17px"))
        t = self.all_tokens(tray_icon_size="nan", tray_rows="x")
        self.assertEqual((t["trayicon"], t["trayheight"]), ("20px", "34px"))

    def test_square_bar_can_be_opaque(self):
        self.assertEqual(self.tokens("0", "1.0"), "1")


class WriteTest(unittest.TestCase):
    def test_autohide_and_task_text(self):
        cfg = dict(bar.DEFAULTS, autohide="800", layer="bottom", task_text="false", icon_theme="Adwaita",
                   clock_format="{{autohide}}", wallpaper="false")
        bar.write(cfg, False)
        text = open(bar.BAR).read()
        for want in ('layer = "top"', "margin = 0", 'exclusive_zone = "0"', "sensor = 800", 'IconTheme = "Adwaita"',
                     'time_format = "{{autohide}}"'):
            self.assertIn(want, text)
        self.assertIn("labels = false", open(os.path.join(bar.CFG, "sfwbar", "taskbar.widget")).read())

    def test_tray_keys(self):
        self.assertEqual(bar.check("tray_rows", "2"), "2")
        self.assertEqual(bar.check("tray_icon_size", "32"), "32")
        for key, val in (("tray_rows", "0"), ("tray_rows", "4"), ("tray_icon_size", "8"), ("tray_icon_size", "x")):
            with self.assertRaises(SystemExit):
                bar.check(key, val)
        bar.write(dict(bar.DEFAULTS, wallpaper="false", tray_rows="2"), False)
        text = open(bar.BAR).read()
        self.assertRegex(text, r"tray \{\s+rows = 2")
        bar.write(dict(bar.DEFAULTS, wallpaper="false", tray="false"), False)
        self.assertNotRegex(open(bar.BAR).read(), r"tray \{")

    def test_defaults_keep_the_old_behaviour(self):
        bar.write(dict(bar.DEFAULTS, wallpaper="false"), False)
        text = open(bar.BAR).read()
        for want in ('layer = "top"', 'exclusive_zone = "auto"', "margin = 4", 'time_format = "%H:%M"'):
            self.assertIn(want, text)
        self.assertNotIn("sensor", text)
        self.assertNotIn("IconTheme", text)


if __name__ == "__main__":
    unittest.main()
