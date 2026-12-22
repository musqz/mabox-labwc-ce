import os
import re
import unittest

scripts = os.path.join(os.path.dirname(__file__), "..", "lib", "scripts")


class YadOptionsTest(unittest.TestCase):
    def test_no_zenity_dialog_types(self):
        """yad exits 255 without a window on these."""
        for name in os.listdir(scripts):
            path = os.path.join(scripts, name)
            if not os.path.isfile(path):
                continue
            with open(path, encoding="utf-8") as f:
                for line in f:
                    if "yad" in line:
                        self.assertIsNone(re.search(r"--(error|question|info|warning)\b", line), f"{name}: {line.strip()}")
