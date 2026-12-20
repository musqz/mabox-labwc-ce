import importlib.machinery
import importlib.util
import os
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
    def test_writes_the_mabox_thumbnail(self):
        img = os.path.join(tmp, "wall.png")
        subprocess.run(["magick", "-size", "800x300", "xc:red", img], check=True)
        out = os.path.join(tmp, ".config", "mabox", "wpthumb.png")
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
        d = os.path.join(home, ".config", "mabox")
        os.makedirs(d)
        patch = mock.patch.dict(os.environ, {"HOME": home})
        patch.start()
        self.addCleanup(patch.stop)
        for err in (FileNotFoundError(), subprocess.TimeoutExpired("magick", 20)):
            with mock.patch.object(mc.subprocess, "run", side_effect=err):
                mc.write_wpthumb("/x.png")
        self.assertEqual([f for f in os.listdir(d) if f != "wpthumb.png"], [])


class LogosTest(unittest.TestCase):
    def test_logos_get_the_accent_and_text_colors(self):
        c = {"accent": "#46b975", "fg": "#c9cacf"}
        with mock.patch.object(mc.shutil, "which", return_value="/usr/bin/mabox-logo"), mock.patch.object(mc.subprocess, "run") as run:
            mc.write_logos(c)
        self.assertEqual(run.call_args.args[0], ["mabox-logo", "colors", "#46b975", "#c9cacf"])
        with mock.patch.object(mc.shutil, "which", return_value=None), mock.patch.object(mc.subprocess, "run") as run:
            mc.write_logos(c)
        run.assert_not_called()

    def test_apply_writes_the_logos_only_in_a_wayland_session(self):
        c = {"accent": "#1", "fg": "#2"}
        for display, calls in (("wayland-1", 1), ("", 0)):
            with mock.patch.dict(os.environ, {"WAYLAND_DISPLAY": display}), mock.patch.object(mc, "write_all"), mock.patch.object(mc, "write_logos") as logos, \
                    mock.patch.object(mc.subprocess, "run"), mock.patch.object(mc, "restart_bar"), mock.patch.object(mc.mbwl_conf, "restart_conky"):
                mc.apply(c, "wallpaper", "/w.png", True)
            self.assertEqual(logos.call_count, calls)


if __name__ == "__main__":
    unittest.main()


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
