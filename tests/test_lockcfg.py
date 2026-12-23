import importlib.machinery
import importlib.util
import os
import tempfile
import unittest
from unittest import mock

path = os.path.join(os.path.dirname(__file__), "..", "lib", "scripts", "mbwl-lockcfg")
spec = importlib.util.spec_from_loader("mbwl_lockcfg", importlib.machinery.SourceFileLoader("mbwl_lockcfg", path))
lc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lc)


class Check(unittest.TestCase):
    def test_accepts_values(self):
        self.assertEqual(lc.check("background", "blur"), "blur")
        self.assertEqual(lc.check("blur", "30"), "30")
        self.assertEqual(lc.check("wallpaper", ""), "")

    def test_rejects_bad_values(self):
        for key, val in (("background", "video"), ("blur", "0"), ("blur", "31"), ("fill", "zoom"), ("wallpaper", "/no/such.png"), ("dim", "81"), ("color", "red")):
            with self.assertRaises(ValueError):
                lc.check(key, val)


class Theme(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        open(os.path.join(self.dir, "t.theme"), "w").write(
            'ringcolor=ff00ffcc\nfont=Ubuntu\ntime_format=%H:%M\nlocktext="Hi"\nkeyhlcolor=nothex\nbgcolor=000000ff\n')
        patch = mock.patch.object(lc, "theme_files", lambda: {"t": (os.path.join(self.dir, "t.theme"), True)})
        patch.start()
        self.addCleanup(patch.stop)

    def test_maps_known_keys_and_drops_the_rest(self):
        self.assertEqual(lc.theme_args("t", False), ["--ring-color", "ff00ffcc", "--font", "Ubuntu", "--color", "000000ff"])

    def test_time_format_needs_effects(self):
        self.assertEqual(lc.theme_args("t", True)[4:6], ["--timestr", "%H:%M"])

    def test_import_copies_only_good_names(self):
        src, dest = tempfile.mkdtemp(), tempfile.mkdtemp()
        for n in ("a.theme", "bad name.theme", "c.txt"):
            open(os.path.join(src, n), "w").write("x=1\n")
        with mock.patch.object(lc.mbwl_conf, "cfg_dir", lambda: dest):
            lc.theme_import(src)
        self.assertEqual(os.listdir(os.path.join(dest, "lock-themes")), ["a.theme"])

    def test_import_keeps_own_themes(self):
        src, dest = tempfile.mkdtemp(), tempfile.mkdtemp()
        os.makedirs(os.path.join(dest, "lock-themes"))
        open(os.path.join(dest, "lock-themes", "a.theme"), "w").write("own\n")
        open(os.path.join(src, "a.theme"), "w").write("other\n")
        with mock.patch.object(lc.mbwl_conf, "cfg_dir", lambda: dest):
            lc.theme_import(src)
        self.assertEqual(open(os.path.join(dest, "lock-themes", "a.theme")).read(), "own\n")


class Args(unittest.TestCase):
    def args(self, fx, **cfg):
        with mock.patch.object(lc, "settings", lambda: {**lc.DEFAULTS, **cfg}), mock.patch.object(lc, "effects", lambda: fx):
            return lc.args()

    def test_color_background_has_no_image(self):
        self.assertEqual(self.args(False, indicator="true"), ["--indicator-idle-visible"])

    def test_effects_options_skipped_with_plain_swaylock(self):
        self.assertEqual(self.args(False, clock="true", background="screenshot"), [])
        self.assertEqual(self.args(True, clock="true", background="screenshot"), ["--screenshots", "--effect-blur", "10x3", "--clock"])

    def test_preview_swatch_takes_the_theme_color(self):
        with mock.patch.object(lc, "settings", lambda: {**lc.DEFAULTS, "theme": "t"}), \
             mock.patch.object(lc, "theme_args", lambda *_: ["--color", "ff0000ff"]):
            self.assertEqual(lc.preview(), ",,,,swatch=#ff0000\n")


if __name__ == "__main__":
    unittest.main()
