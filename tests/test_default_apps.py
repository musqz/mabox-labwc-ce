import os
import subprocess
import tempfile
import unittest

TOOL = os.path.join(os.path.dirname(__file__), "..", "lib", "scripts", "mbwl-default-apps")


class DefaultAppsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = self.tmp.name
        os.makedirs(os.path.join(root, "data", "applications"))
        with open(os.path.join(root, "data", "applications", "fm.desktop"), "w") as fh:
            fh.write("[Desktop Entry]\nType=Application\nName=Files, two\nMimeType=inode/directory;\n")
        self.env = dict(os.environ, HOME=root, XDG_CONFIG_HOME=os.path.join(root, "config"), XDG_DATA_HOME=os.path.join(root, "data"),
                        XDG_DATA_DIRS=os.path.join(root, "none"), XDG_CONFIG_DIRS=os.path.join(root, "none"))

    def run_tool(self, *args):
        return subprocess.run([TOOL, *args], env=self.env, capture_output=True, text=True, check=True).stdout

    def test_a_set_app_is_marked_in_the_menu(self):
        self.assertIn("File manager: Not set,^checkout(defapp_files)", self.run_tool("menu"))
        self.run_tool("set", "files", "fm.desktop")
        menu = self.run_tool("menu")
        self.assertIn("File manager: Files  two,^checkout(defapp_files)", menu)
        self.assertIn("◉ Files  two,mbwl-settings", menu)


if __name__ == "__main__":
    unittest.main()
