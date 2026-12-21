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
        self.assertEqual(pc.swayidle_args(cfg), ["swayidle", "-w", "before-sleep", "mbwl-lock"])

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
