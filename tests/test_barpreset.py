import importlib.machinery
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib", "scripts"))
import mbwl_barpreset as presets  # noqa: E402
import mbwl_conf  # noqa: E402

bar = None


def setUpModule():
    global bar, tmp, env
    tmp = tempfile.mkdtemp()
    env = {k: os.environ.get(k) for k in ("XDG_CONFIG_HOME", "XDG_CACHE_HOME", "WAYLAND_DISPLAY")}
    os.environ["XDG_CONFIG_HOME"] = os.path.join(tmp, "config")
    os.environ["XDG_CACHE_HOME"] = os.path.join(tmp, "cache")
    os.environ.pop("WAYLAND_DISPLAY", None)
    path = os.path.join(os.path.dirname(__file__), "..", "lib", "scripts", "mbwl-bar")
    spec = importlib.util.spec_from_loader("mbwl_bar_preset", importlib.machinery.SourceFileLoader("mbwl_bar_preset", path))
    bar = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bar)


def tearDownModule():
    for k, v in env.items():
        os.environ.pop(k, None) if v is None else os.environ.update({k: v})
    shutil.rmtree(tmp, ignore_errors=True)


def _has_card_font() -> bool:
    if not shutil.which("magick"):
        return False
    out = subprocess.run(["magick", "-list", "font"], capture_output=True, text=True, check=False).stdout
    return re.search(r"^\s*Font: Noto-Sans-Bold$", out, re.M) is not None


HAS_CARD_FONT = _has_card_font()


class PresetTest(unittest.TestCase):
    def setUp(self):
        shutil.rmtree(mbwl_conf.cfg_dir(), ignore_errors=True)
        os.makedirs(mbwl_conf.cfg_dir())
        shipped = mock.patch.object(presets, "SHIPPED", [os.path.join(os.path.dirname(__file__), "..", "configs", "bar-presets")])
        shipped.start()
        self.addCleanup(shipped.stop)
        patch = mock.patch.object(bar, "write")
        self.write = patch.start()
        self.addCleanup(patch.stop)

    def run_cmd(self, *args):
        bar.preset_cmd(list(args), bar.load(), False)

    def test_built_ins_are_listed_and_protected(self):
        self.assertTrue({"Round capsules", "Square icons", "Transparent capsules", "Flat blocks"} <= set(presets.names()))
        for cmd in (("delete", "Round capsules"), ("rename", "Round capsules", "x"), ("save", "Round capsules")):
            with self.assertRaises(SystemExit, msg=cmd):
                self.run_cmd(*cmd)

    def test_built_ins_set_their_own_layout(self):
        for n in ("Round capsules", "Square icons", "Transparent capsules", "Flat blocks", "Frame", "Color blocks", "Dock", "Color text", "Color islands"):
            self.assertTrue({"width", "floating", "margin"} <= set(presets.read(n)), n)

    def test_shipped_presets_are_valid(self):
        for n in presets.names():
            for k, v in presets.read(n).items():
                self.assertIn(k, bar.DEFAULTS, n)
                self.assertTrue(bar.valid(k, v), f"{n}: {k}={v}")

    def test_save_skips_output_and_round_trips(self):
        mbwl_conf.save("bar", {"width": "55", "edge": "bottom", "output": "HDMI-A-1"})
        self.run_cmd("save", "mine")
        got = presets.read("mine")
        self.assertEqual((got["width"], got["edge"]), ("55", "bottom"))
        self.assertNotIn("output", got)
        mbwl_conf.save("bar", {"width": "30"})
        self.run_cmd("load", "mine")
        self.assertEqual(bar.load()["width"], "55")
        self.assertEqual(bar.load()["edge"], "bottom")
        self.write.assert_called()

    def test_load_keeps_the_screen_choice(self):
        self.run_cmd("save", "mine")
        mbwl_conf.save("bar", {"output": "DP-1"})
        self.run_cmd("load", "mine")
        self.assertEqual(bar.load()["output"], "DP-1")

    def test_launchers_are_saved_and_restored(self):
        open(bar.LAUNCHERS, "w").write("a,b,c\n")
        self.run_cmd("save", "mine")
        open(bar.LAUNCHERS, "w").write("x,y,z\n")
        self.run_cmd("load", "mine")
        self.assertEqual(open(bar.LAUNCHERS).read(), "a,b,c\n")

    def test_load_refuses_a_bad_preset(self):
        os.makedirs(presets.user_dir())
        for text in ("width=500\n", "nonsense=1\n", "taskbar=maybe\n"):
            open(os.path.join(presets.user_dir(), "bad.conf"), "w").write(text)
            with self.assertRaises(SystemExit, msg=text):
                self.run_cmd("load", "bad")
        self.write.assert_not_called()

    def test_load_unknown_and_bad_names(self):
        with self.assertRaises(SystemExit):
            self.run_cmd("load", "nope")
        for bad in ("../x", "a/b", "", " pad", ".hid", "x" * 41):
            with self.assertRaises(SystemExit, msg=bad):
                self.run_cmd("save", bad)

    def test_rename_and_delete(self):
        self.run_cmd("save", "one")
        open(presets.png("one"), "w").write("png")
        self.run_cmd("rename", "one", "two")
        self.assertIn("two", presets.names())
        self.assertNotIn("one", presets.names())
        self.assertTrue(os.path.isfile(presets.png("two")))
        self.run_cmd("save", "three")
        with self.assertRaises(SystemExit):
            self.run_cmd("rename", "two", "three")
        self.run_cmd("delete", "two")
        self.assertNotIn("two", presets.names())
        self.assertFalse(os.path.exists(presets.png("two")))

    def test_delete_reopen_removes_the_preset_and_opens_the_panel(self):
        self.run_cmd("save", "gone")
        with mock.patch.object(bar.os, "execvp") as ex:
            self.run_cmd("delete", "gone", "--reopen")
        self.assertNotIn("gone", presets.names())
        self.assertEqual(ex.call_args[0][0], "mbwl-menu")

    def test_active_is_the_preset_equal_to_the_settings(self):
        self.assertEqual(presets.active(bar.load()), "Flat blocks")  # the default look
        mbwl_conf.save("bar", {"width": "33"})
        self.assertEqual(presets.active(bar.load()), "")
        self.run_cmd("save", "mine")
        self.assertEqual(presets.active(bar.load()), "mine")
        mbwl_conf.save("bar", {"width": "34"})
        self.assertEqual(presets.active(bar.load()), "")

    def test_menu_quotes_names_and_marks_the_active_preset(self):
        mbwl_conf.save("bar", {"width": "33"})
        self.run_cmd("save", "my bar")
        text = bar.preset_menu(bar.load())
        self.assertIn("◉ my bar,mbwl-bar preset load 'my bar',preferences-desktop,,keep=1 refresh=1\n", text)
        self.assertIn("○ Round capsules,", text)
        open(presets.png("my bar"), "w").close()
        text = bar.preset_menu(bar.load())
        self.assertIn("◉ my bar,mbwl-bar preset load 'my bar',preferences-desktop,", text)  # an empty file is no image: a text row keeps the name
        self.assertIn("^tag(barpresetdelete)\nmy bar,", text)
        self.assertIn("preset delete 'my bar' --reopen,edit-delete", text)
        self.assertNotIn("Round capsules,mbwl-bar preset delete", text)

    @unittest.skipUnless(HAS_CARD_FONT, "needs imagemagick and the Noto Sans Bold font")
    def test_card_is_cached_and_follows_the_state(self):
        os.makedirs(presets.user_dir())
        os.environ["XDG_CACHE_HOME"] = os.path.join(tmp, "cache")
        presets.save("c", bar.DEFAULTS)
        import subprocess
        subprocess.run(["magick", "-size", "300x30", "xc:red", presets.png("c")], check=True)
        idle, w = presets.card("c", False, 0)
        self.assertEqual(w, 300 + 16 + 260)  # enlarged to 560 wide plus padding
        self.assertEqual(presets.card("c", False, 0)[0], idle)
        self.assertNotEqual(presets.card("c", True, 0)[0], idle)
        self.assertNotEqual(presets.card("c", False, 1)[0], idle)
        presets.prune_cards({idle})
        self.assertEqual(os.listdir(presets.cards_dir()), [os.path.basename(idle)])

    def test_geometry(self):
        out = [{"name": "A", "enabled": True, "scale": 1, "position": {"x": 100, "y": 50}, "transform": "normal",
                "modes": [{"width": 1000, "height": 600, "current": True}]}]
        cfg = {**bar.DEFAULTS, "width": "50", "thickness": "30", "margin": "10", "floating": "true"}
        fake = mock.Mock(stdout=__import__("json").dumps(out))
        with mock.patch.object(bar.subprocess, "run", return_value=fake):
            self.assertEqual(bar.bar_geometry(cfg), "350,60 500x30")
            self.assertEqual(bar.bar_geometry({**cfg, "edge": "bottom"}), "350,610 500x30")
            self.assertEqual(bar.bar_geometry({**cfg, "width": "100"}), "110,60 980x30")
            self.assertEqual(bar.bar_geometry({**cfg, "output": "B"}), "")


if __name__ == "__main__":
    unittest.main()
