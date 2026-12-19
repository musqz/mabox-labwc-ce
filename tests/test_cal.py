import importlib.machinery
import importlib.util
import os
import unittest

cal = None


def setUpModule():
    global cal
    path = os.path.join(os.path.dirname(__file__), "..", "lib", "scripts", "mbwl-cal")
    spec = importlib.util.spec_from_loader("mbwl_cal", importlib.machinery.SourceFileLoader("mbwl_cal", path))
    cal = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cal)


class CalTest(unittest.TestCase):
    def test_number_clamps_and_falls_back(self):
        self.assertEqual(cal.number({"font_size": "99"}, "font_size", 13, 8, 40), 40)
        self.assertEqual(cal.number({"font_size": "2"}, "font_size", 13, 8, 40), 8)
        self.assertEqual(cal.number({"font_size": "big"}, "font_size", 13, 8, 40), 13)
        self.assertEqual(cal.number({}, "font_size", 13, 8, 40), 13)

    def test_css_uses_colors(self):
        out = cal.css(dict(cal.COLORS, accent="#123456"), 15, 6, 2)
        self.assertIn("#123456", out)
        self.assertIn("font-size: 15px", out)
        self.assertIn("border: 2px solid", out)


if __name__ == "__main__":
    unittest.main()
