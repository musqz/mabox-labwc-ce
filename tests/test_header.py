import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib", "scripts"))
import mbwl_header  # noqa: E402


class HeaderTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.makedirs(os.path.join(self.tmp.name, "musbox"))
        self.old = {k: os.environ.get(k) for k in ("XDG_CONFIG_HOME", "XDG_CACHE_HOME")}
        os.environ["XDG_CONFIG_HOME"] = self.tmp.name
        mbwl_header.CACHE = os.path.join(self.tmp.name, "cache")

    def tearDown(self):
        for k, v in self.old.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        self.tmp.cleanup()

    def conf(self, text):
        with open(os.path.join(self.tmp.name, "musbox", "mbwl.conf"), "w", encoding="utf-8") as f:
            f.write("[menu]\n" + text)

    def test_default_is_the_picture(self):
        self.assertEqual(mbwl_header.mode("music"), "thumb")

    def test_menu_overrides_global(self):
        self.conf("header = off\nheader_music = thumb\n")
        self.assertEqual(mbwl_header.mode("music"), "thumb")
        self.assertEqual(mbwl_header.mode("start"), "off")
        self.assertEqual(mbwl_header.mode("wallpaper"), "thumb")

    def test_removed_logo_modes_fall_back_to_the_picture(self):
        self.conf("header = both\nheader_music = logo\n")
        self.assertEqual(mbwl_header.mode("start"), "thumb")
        self.assertEqual(mbwl_header.mode("music"), "thumb")

    def test_off_gives_no_row(self):
        self.conf("header = off\n")
        self.assertEqual(mbwl_header.row("start"), "")

    def test_row_writes_the_image(self):
        self.conf("header = thumb\n")
        line = mbwl_header.row("music", bars=True)
        self.assertTrue(line.startswith(",,") and line.endswith(",,banner=1 header=1"))
        self.assertTrue(os.path.isfile(line.split(",,")[1]))


if __name__ == "__main__":
    unittest.main()
