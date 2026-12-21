import importlib.machinery
import importlib.util
import os
import unittest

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
        for key, val in (("background", "video"), ("blur", "0"), ("blur", "31"), ("fill", "zoom"), ("wallpaper", "/no/such.png"), ("color", "red")):
            with self.assertRaises(ValueError):
                lc.check(key, val)


class Args(unittest.TestCase):
    def test_color_background_has_no_image(self):
        lc.settings = lambda: {**lc.DEFAULTS, "indicator": "true"}
        self.assertEqual(lc.args(), ["--indicator-idle-visible"])


if __name__ == "__main__":
    unittest.main()
