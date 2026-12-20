import importlib.machinery
import importlib.util
import os
import unittest

path = os.path.join(os.path.dirname(__file__), "..", "lib", "scripts", "mbwl-notifycfg")
spec = importlib.util.spec_from_loader("mbwl_notifycfg", importlib.machinery.SourceFileLoader("mbwl_notifycfg", path))
nc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(nc)


class SetValue(unittest.TestCase):
    def test_timeout_sets_low_to_half(self):
        cfg = dict(nc.DEFAULT)
        nc.set_value(cfg, "timeout", "10")
        self.assertEqual((cfg["timeout"], cfg["timeout-low"], cfg["timeout-critical"]), (10, 5, 0))

    def test_position(self):
        cfg = dict(nc.DEFAULT)
        nc.set_value(cfg, "position", "bottom-left")
        self.assertEqual((cfg["positionY"], cfg["positionX"]), ("bottom", "left"))

    def test_rejects_bad_values(self):
        cfg = dict(nc.DEFAULT)
        for key, val in (("timeout", "999"), ("width", "10"), ("position", "middle"), ("color", "red")):
            with self.assertRaises(ValueError):
                nc.set_value(cfg, key, val)


if __name__ == "__main__":
    unittest.main()
