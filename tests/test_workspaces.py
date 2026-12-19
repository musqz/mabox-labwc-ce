import importlib.machinery
import importlib.util
import os
import shutil
import tempfile
import unittest

ws = None
RC = """<labwc_config>
  <!--
    <desktops number="4" />
    <desktops>
      <names>
        <name>Workspace 1</name>
      </names>
    </desktops>
  -->
  <desktops>
    <popupTime>1000</popupTime>
    <names>
      <name>1</name>
      <name>2</name>
    </names>
  </desktops>
</labwc_config>
"""


def setUpModule():
    global ws, tmp, old
    tmp = tempfile.mkdtemp()
    old = {k: os.environ.get(k) for k in ("XDG_CONFIG_HOME", "WAYLAND_DISPLAY")}
    os.environ["XDG_CONFIG_HOME"] = tmp
    os.environ.pop("WAYLAND_DISPLAY", None)
    path = os.path.join(os.path.dirname(__file__), "..", "lib", "scripts", "mbwl-workspaces")
    spec = importlib.util.spec_from_loader("mbwl_workspaces", importlib.machinery.SourceFileLoader("mbwl_workspaces", path))
    ws = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ws)


def tearDownModule():
    for k, v in old.items():
        os.environ.pop(k, None) if v is None else os.environ.update({k: v})
    shutil.rmtree(tmp, ignore_errors=True)


class WorkspacesTest(unittest.TestCase):
    def setUp(self):
        os.makedirs(os.path.dirname(ws.RC), exist_ok=True)
        open(ws.RC, "w").write(RC)

    def text(self):
        return open(ws.RC).read()

    def test_add_and_remove_touch_only_the_live_names(self):
        ws.main(["add"])
        self.assertEqual(self.text(), RC.replace("      <name>2</name>\n", "      <name>2</name>\n      <name>3</name>\n"))
        ws.main(["remove"])
        ws.main(["remove"])
        self.assertEqual(self.text(), RC.replace("      <name>2</name>\n", ""))

    def test_limits(self):
        with self.assertRaises(SystemExit):
            ws.main(["remove"]), ws.main(["remove"])
        for _ in range(8):
            ws.main(["add"])
        with self.assertRaises(SystemExit):
            ws.main(["add"])

    def test_named_workspaces_keep_their_prefix(self):
        open(ws.RC, "w").write(RC.replace("<name>2</name>", "<name>Workspace 2</name>"))
        ws.main(["add"])
        self.assertIn("<name>Workspace 3</name>", self.text())

    def test_rename_and_icons(self):
        ws.main(["rename", "2", "Web"])
        self.assertIn("<name>Web</name>", self.text())
        ws.main(["icon", "2", "W"])
        self.assertEqual(ws.icons(["1", "Web"]), {"1": "❶", "Web": "W"})
        ws.main(["icon", "2"])
        self.assertEqual(ws.icons(["1", "Web"])["Web"], "❷")

    def test_duplicate_names_and_icon_cleanup(self):
        with self.assertRaises(SystemExit):
            ws.main(["rename", "2", "1"])
        ws.main(["add"])
        ws.main(["icon", "3", "X"])
        ws.main(["remove"])
        ws.main(["add"])
        self.assertEqual(ws.icons(["1", "2", "3"])["3"], "❸")

    def test_symlinked_rc_keeps_the_link(self):
        real = os.path.join(tmp, "real-rc.xml")
        open(real, "w").write(RC)
        os.remove(ws.RC)
        os.symlink(real, ws.RC)
        ws.main(["add"])
        self.assertTrue(os.path.islink(ws.RC))
        self.assertIn("<name>3</name>", open(real).read())

    def test_rejects_markup_and_bad_index(self):
        for args in (["rename", "1", "<b>"], ["rename", "1", "a,b"], ["rename", "3", "x"], ["icon", "0", "x"], ["icon", "1", "a&b"]):
            with self.assertRaises(SystemExit, msg=str(args)):
                ws.main(args)


if __name__ == "__main__":
    unittest.main()
