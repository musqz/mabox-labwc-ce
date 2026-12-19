import importlib.machinery
import importlib.util
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib", "mbwl-menu"))
from mbwl_menu.csvparse import parse  # noqa: E402

root = os.path.join(os.path.dirname(__file__), "..")
path = os.path.join(root, "lib", "scripts", "mbwl-settings")
spec = importlib.util.spec_from_loader("mbwl_settings", importlib.machinery.SourceFileLoader("mbwl_settings", path))
st = importlib.util.module_from_spec(spec)
spec.loader.exec_module(st)


class SettingsTest(unittest.TestCase):
    def render(self, bar):
        st.LISTS = [os.path.join(root, "lists", "settings.csv")]
        st.output = lambda *cmd: ""
        st.status = lambda tool: bar if tool == "mbwl-bar" else ({"icon_size": "0"} if tool == "mbwl-menucfg" else {})
        st.header = lambda: ""
        return st.render()

    def items(self, text):
        return {i.desc: i for i in parse(text)["barmore"] if i.kind == "item"}

    def test_menu_look_markers(self):
        items = {i.desc: i for i in parse(self.render({}))["menulook"] if i.kind == "item"}
        self.assertIn("● No icons", items)

    def test_value_markers(self):
        items = self.items(self.render({"task_text": "true", "layer": "bottom", "clock_format": "%a %H:%M", "autohide": "0"}))
        self.assertTrue(items["● Titles in the taskbar"])
        self.assertIn("● Weekday and time", items)
        self.assertIn("○ Time", items)
        self.assertIn("● Below windows", items)
        self.assertIn("○ Above windows", items)
        self.assertIn("● Off", items)

    def test_clock_command_keeps_format_and_quotes(self):
        items = self.items(self.render({}))
        self.assertIn("'clock_format=%a %d %b %H:%M'", items["○ Date and time"].cmd)

    def test_icon_themes(self):
        import tempfile
        base = tempfile.mkdtemp()
        icons = os.path.join(base, "icons")
        for name, body in (("Good", "Directories=48x48/apps\n"), ("Oxygen", "[Icon Theme]\nDirectories=base/48x48/apps\n"),
                           ("Cursors", "[Icon Theme]\nInherits=x\n"), ("bad name", "Directories=1\n"), ("hicolor", "Directories=1\n")):
            os.makedirs(os.path.join(icons, name))
            open(os.path.join(icons, name, "index.theme"), "w").write(body)
        old = {k: os.environ.get(k) for k in ("XDG_DATA_HOME", "XDG_DATA_DIRS", "HOME")}
        self.addCleanup(lambda: [os.environ.pop(k, None) if v is None else os.environ.update({k: v}) for k, v in old.items()])
        os.environ.update(XDG_DATA_HOME=base, XDG_DATA_DIRS="/nonexistent", HOME=base)  # HOME: ~/.icons is searched too
        st.status = lambda tool: {"icon_theme": "Oxygen"}
        lines = st.icon_themes().splitlines()
        self.assertEqual([line.split(",")[0] for line in lines], ["○ Good", "● Oxygen"])
        self.assertIn("icon_theme=Good", lines[0])


if __name__ == "__main__":
    unittest.main()
