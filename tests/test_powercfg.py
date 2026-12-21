import importlib.machinery
import importlib.util
import os
import unittest
from unittest import mock

path = os.path.join(os.path.dirname(__file__), "..", "lib", "scripts", "mbwl-powercfg")
spec = importlib.util.spec_from_loader("mbwl_powercfg", importlib.machinery.SourceFileLoader("mbwl_powercfg", path))
pc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pc)


class Idle(unittest.TestCase):
    def test_swayidle_default(self):
        self.assertEqual(pc.swayidle_args(pc.DEFAULT),
                         ["swayidle", "-w", "timeout", "600", "mbwl-screen-off", "resume", "mbwl-screen-on",
                          "timeout", "300", "mbwl-lock", "before-sleep", "mbwl-lock"])

    def test_swayidle_off(self):
        cfg = {**pc.DEFAULT, "screen": "off", "lock": "off"}
        self.assertEqual(pc.swayidle_args(cfg), ["swayidle", "-w"])

    def test_pointer_hider_seconds_come_off_the_timeouts(self):
        self.assertIn("570", pc.swayidle_args(pc.DEFAULT, 30))
        self.assertIn("270", pc.swayidle_args(pc.DEFAULT, 30))

    def test_lock_off_has_no_before_sleep(self):
        self.assertNotIn("before-sleep", pc.swayidle_args({**pc.DEFAULT, "lock": "off"}))

    def _set(self, *argv, hide=("off", "5")):
        with mock.patch.object(pc.mbwl_conf, "section", return_value={}), mock.patch.object(pc.mbwl_conf, "save") as save, \
                mock.patch.object(pc, "hide_state", return_value=hide), mock.patch.object(pc, "restart_idle"), \
                mock.patch.object(pc.subprocess, "run") as run:
            pc.main(list(argv))
        return save, run

    def test_set_saves_and_toggle_flips(self):
        save, _ = self._set("set", "lock_min=15")
        self.assertEqual(save.call_args[0][1]["lock_min"], "15")
        save, _ = self._set("toggle", "lock")
        self.assertEqual(save.call_args[0][1]["lock"], "off")

    def test_hide_seconds_do_not_turn_the_hider_on(self):
        _, run = self._set("set", "hide_sec=30", hide=("off", "5"))
        run.assert_not_called()

    def test_set_rejects_bad_input(self):
        for bad in ("lock_min=0", "screen=maybe", "color=red", "x"):
            with self.assertRaises(SystemExit):
                self._set("set", bad)

    def test_bad_stored_values_fall_back(self):
        with mock.patch.object(pc.mbwl_conf, "section", return_value={"screen_min": "0", "lock": "maybe"}):
            cfg = pc.load()
        self.assertEqual((cfg["screen_min"], cfg["lock"]), (pc.DEFAULT["screen_min"], pc.DEFAULT["lock"]))

    def test_number(self):
        self.assertEqual(pc.number("15", 1, 1440), "15")
        for bad in ("0", "1441", "x", "-1", ""):
            with self.assertRaises(ValueError):
                pc.number(bad, 1, 1440)


if __name__ == "__main__":
    unittest.main()
