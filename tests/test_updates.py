import os
import shutil
import subprocess
import sys
import tempfile
import unittest

root = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(root, "lib", "mbwl-menu"))
from mbwl_menu.csvparse import parse  # noqa: E402

SCRIPT = os.path.join(root, "lib", "scripts", "mbwl-updates")


class UpdatesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.env = {**os.environ, "XDG_RUNTIME_DIR": self.tmp, "XDG_CONFIG_HOME": os.path.join(self.tmp, "config")}
        os.makedirs(os.path.join(self.tmp, "mbwl-updates"))

    def source(self, name, lines):
        with open(os.path.join(self.tmp, "mbwl-updates", name), "w") as f:
            f.write("".join(f"pkg{i} 1 -> 2\n" for i in range(lines)))

    def run_script(self, *args):
        return subprocess.run([SCRIPT, *args], env=self.env, capture_output=True, text=True).stdout

    def test_menu_header_is_one_separator(self):
        self.source("repo", 10)
        self.source("aur", 2)
        first = parse(self.run_script("--menu", "bar"))["root"][0]
        # a comma in the header would split it into a clickable item
        self.assertEqual((first.kind, first.desc), ("sep", "12 updates: 10 repo / 2 AUR"))

    def test_bar_json(self):
        self.assertIn('"class": "ok"', self.run_script("bar"))
        self.source("repo", 3)
        self.assertIn('"text": "3"', self.run_script("bar"))

    def test_interval(self):
        self.assertIn("interval=360", self.run_script("status"))
        self.run_script("interval", "180")
        self.assertIn("interval=180", self.run_script("status"))
        subprocess.run([SCRIPT, "interval", "5"], env=self.env, capture_output=True)
        self.assertIn("interval=180", self.run_script("status"))


if __name__ == "__main__":
    unittest.main()
