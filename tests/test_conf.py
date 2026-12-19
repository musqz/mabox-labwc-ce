import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib", "scripts"))
import mbwl_conf  # noqa: E402


class ConfTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        old = os.environ.get("XDG_CONFIG_HOME")
        self.addCleanup(lambda: os.environ.pop("XDG_CONFIG_HOME") if old is None else os.environ.update(XDG_CONFIG_HOME=old))
        os.environ["XDG_CONFIG_HOME"] = self.tmp
        self.dir = mbwl_conf.cfg_dir()
        os.makedirs(self.dir)
        self.addCleanup(shutil.rmtree, self.tmp)

    def write(self, name, text):
        open(os.path.join(self.dir, name), "w").write(text)

    def test_missing_files_give_the_default(self):
        self.assertEqual(mbwl_conf.get("bar", "edge", "top"), "top")

    def test_old_file_is_the_fallback(self):
        self.write("bar.conf", "edge=bottom\nwidth=90\n")
        self.assertEqual(mbwl_conf.get("bar", "edge", "top"), "bottom")

    def test_mbwl_conf_wins_over_the_old_file(self):
        self.write("bar.conf", "edge=bottom\nwidth=90\n")
        self.write("mbwl.conf", "[bar]\nedge = top\n")
        self.assertEqual(mbwl_conf.get("bar", "edge", "x"), "top")
        self.assertEqual(mbwl_conf.get("bar", "width", "x"), "90")

    def test_empty_value_and_hash_are_kept(self):
        self.write("mbwl.conf", "[wallpaper]\nbar_left =\nbar_border = #ffffff\n")
        self.assertEqual(mbwl_conf.get("wallpaper", "bar_left", "random"), "")
        self.assertEqual(mbwl_conf.get("wallpaper", "bar_border", "white"), "#ffffff")

    def test_save_replaces_one_section_only(self):
        self.write("mbwl.conf", "[wallpaper]\npage_size = 5\n")
        mbwl_conf.save("bar", {"edge": "top", "output": "HDMI-A-2"})
        self.assertEqual(mbwl_conf.get("wallpaper", "page_size", "40"), "5")
        self.assertEqual(mbwl_conf.section("bar"), {"edge": "top", "output": "HDMI-A-2"})

    def test_save_on_a_broken_file_keeps_a_backup(self):
        self.write("mbwl.conf", "[wallpaper]\nbar_left = favorite\nfoo\n")
        mbwl_conf.save("bar", {"Edge": "top"})
        self.assertIn("bar_left", open(os.path.join(self.dir, "mbwl.conf.bak")).read())
        self.assertEqual(mbwl_conf.section("bar"), {"Edge": "top"})

    def test_broken_file_does_not_raise(self):
        self.write("mbwl.conf", "no section here\n[bar\n")
        self.assertEqual(mbwl_conf.get("bar", "edge", "top"), "top")


if __name__ == "__main__":
    unittest.main()
