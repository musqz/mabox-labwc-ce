import importlib.machinery
import importlib.util
import os
import shutil
import stat
import tempfile
import unittest
from unittest import mock

root = os.path.join(os.path.dirname(__file__), "..")
path = os.path.join(root, "lib", "scripts", "mbwl-volume")
spec = importlib.util.spec_from_loader("mbwl_volume", importlib.machinery.SourceFileLoader("mbwl_volume", path))
vol = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vol)


class VolumeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.calls = []
        self.out = "Volume: 0.45\n"

    def wpctl(self, *args):
        self.calls.append(args)
        return self.out if args[0] == "get-volume" else ""

    def run_cmd(self, *argv, wob=True):
        fifo = os.path.join(self.tmp, "wob.sock")
        if not os.path.exists(fifo):
            os.mkfifo(fifo)
        reader = os.open(fifo, os.O_RDONLY | os.O_NONBLOCK)  # wob keeps the fifo open; without a reader the data is dropped
        with mock.patch.object(vol, "wpctl", self.wpctl), mock.patch.object(vol, "FIFO", fifo), \
                mock.patch.object(vol, "wob_running", return_value=wob), \
                mock.patch.object(vol.shutil, "which", return_value=None):
            vol.main(list(argv))
        try:
            return os.read(reader, 100).decode()
        except BlockingIOError:
            return ""
        finally:
            os.close(reader)

    def test_up_raises_unmutes_and_shows_the_level(self):
        self.assertEqual(self.run_cmd("up"), "45\n")
        self.assertIn(("set-volume", "-l", "1.0", "@DEFAULT_AUDIO_SINK@", "5%+"), self.calls)
        self.assertIn(("set-mute", "@DEFAULT_AUDIO_SINK@", "0"), self.calls)

    def test_down_and_mute(self):
        self.run_cmd("down")
        self.assertIn(("set-volume", "@DEFAULT_AUDIO_SINK@", "5%-"), self.calls)
        self.out = "Volume: 0.45 [MUTED]\n"
        self.assertEqual(self.run_cmd("mute"), "0\n")
        self.assertIn(("set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"), self.calls)

    def test_nothing_is_written_without_wob(self):
        self.assertEqual(self.run_cmd("up", wob=False), "")

    def test_colors_go_into_the_wob_config(self):
        cfg = os.path.join(self.tmp, "mabox-labwc-ce")
        os.makedirs(cfg)
        with open(os.path.join(cfg, "colors.conf"), "w") as fh:
            fh.write("bg=#112233\naccent=#ff0000\nwallpaper=/x\n")
        with mock.patch.object(vol, "CFG", cfg), mock.patch.object(vol, "INI", os.path.join(self.tmp, "wob.ini")):
            vol.write_ini()
        with open(os.path.join(self.tmp, "wob.ini")) as fh:
            text = fh.read()
        self.assertNotIn("[", text)  # wob keys have no section
        self.assertIn("background_color = 112233", text)
        self.assertIn("bar_color = ff0000", text)

    def ini(self):
        with mock.patch.object(vol, "CFG", self.tmp), mock.patch.object(vol, "INI", os.path.join(self.tmp, "wob.ini")):
            vol.write_ini()
        with open(os.path.join(self.tmp, "wob.ini")) as fh:
            return fh.read()

    def test_position_goes_into_the_wob_config(self):
        for pos in ("top", "bottom"):
            with mock.patch.object(vol.mbwl_conf, "get", return_value=pos):
                self.assertIn(f"anchor = {pos}", self.ini())
        with mock.patch.object(vol.mbwl_conf, "get", return_value="center"):
            self.assertNotIn("anchor", self.ini())

    def test_corner_is_one_anchor_line(self):
        with mock.patch.object(vol.mbwl_conf, "get", return_value="top-right"):
            self.assertIn("anchor = top right\n", self.ini())

    def test_unknown_position_falls_back_to_bottom(self):
        with mock.patch.object(vol.mbwl_conf, "get", return_value="sideways"):
            self.assertEqual(vol.position(), "bottom")

    def test_position_command_saves_restarts_and_previews(self):
        with mock.patch.object(vol.mbwl_conf, "save") as save, mock.patch.object(vol.shutil, "which", return_value="/usr/bin/wob"), \
                mock.patch.object(vol, "wob_running", return_value=True), mock.patch.object(vol, "level", return_value=40), \
                mock.patch.object(vol, "show") as show, mock.patch.object(vol.subprocess, "run"), mock.patch.object(vol, "start"):
            vol.main(["position", "top"])
        save.assert_called_once_with("volume", {"position": "top"})
        show.assert_called_once_with(40)

    def test_position_command_starts_a_stopped_wob(self):
        with mock.patch.object(vol.mbwl_conf, "save"), mock.patch.object(vol.shutil, "which", return_value="/usr/bin/wob"), \
                mock.patch.object(vol, "wob_running", return_value=False), mock.patch.object(vol, "level", return_value=None), \
                mock.patch.object(vol, "start") as start:
            vol.main(["position", "top"])
        start.assert_called_once()

    def test_unknown_position_exits(self):
        with mock.patch.object(vol.mbwl_conf, "save") as save:
            with self.assertRaises(SystemExit):
                vol.main(["position", "left"])
        save.assert_not_called()

    def test_corners_sit_closer_to_the_edge(self):
        with mock.patch.object(vol.mbwl_conf, "get", return_value="top-left"):
            self.assertIn("margin = 20\n", self.ini())
        with mock.patch.object(vol.mbwl_conf, "get", return_value="top"):
            self.assertIn("margin = 80\n", self.ini())

    def test_status_prints_the_position(self):
        for stored, want in (("top", "top"), ("sideways", "bottom")):
            with mock.patch.object(vol.mbwl_conf, "get", return_value=stored), mock.patch("builtins.print") as pr:
                vol.main(["status"])
            pr.assert_called_once_with(f"position={want}")

    def test_no_answer_from_wpctl_shows_nothing(self):
        self.out = ""
        self.assertEqual(self.run_cmd("up"), "")

    def test_start_makes_the_fifo_and_runs_wob(self):
        fifo = os.path.join(self.tmp, "wob.sock")
        with mock.patch.object(vol, "FIFO", fifo), mock.patch.object(vol, "INI", os.path.join(self.tmp, "wob.ini")), \
                mock.patch.object(vol, "CFG", self.tmp), mock.patch.object(vol, "wob_running", return_value=False), \
                mock.patch.object(vol.shutil, "which", return_value="/usr/bin/wob"), mock.patch.object(vol.subprocess, "Popen") as popen:
            vol.main(["start"])
        self.assertTrue(stat.S_ISFIFO(os.stat(fifo).st_mode))
        self.assertEqual(popen.call_args[0][0], ["wob", "-c", os.path.join(self.tmp, "wob.ini")])

    def test_start_refuses_a_file_in_the_place_of_the_fifo(self):
        fifo = os.path.join(self.tmp, "wob.sock")
        open(fifo, "w").close()
        with mock.patch.object(vol, "FIFO", fifo), mock.patch.object(vol, "wob_running", return_value=False), \
                mock.patch.object(vol.shutil, "which", return_value="/usr/bin/wob"):
            with self.assertRaises(SystemExit):
                vol.main(["start"])

    def test_restart_does_nothing_without_a_running_wob(self):
        with mock.patch.object(vol, "wob_running", return_value=False), mock.patch.object(vol.subprocess, "run") as run, \
                mock.patch.object(vol, "start") as start:
            vol.main(["restart"])
        run.assert_not_called()
        start.assert_not_called()

    def test_restart_replaces_a_running_wob(self):
        with mock.patch.object(vol, "wob_running", side_effect=[True, False]), mock.patch.object(vol.subprocess, "run") as run, \
                mock.patch.object(vol, "start") as start:
            vol.main(["restart"])
        self.assertEqual(run.call_args[0][0], ["pkill", "-u", str(os.getuid()), "-x", "wob"])
        start.assert_called_once()

    def test_unknown_command_exits(self):
        with self.assertRaises(SystemExit):
            vol.main(["loud"])


if __name__ == "__main__":
    unittest.main()
