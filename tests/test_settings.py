import importlib.machinery
import importlib.util
import os
import re
import shutil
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
        st.mbwl_cava.status = lambda: {}
        return st.render()

    def items(self, text, tag="bar"):
        return {i.desc: i for i in parse(text)[tag] if i.kind == "item"}

    def test_title_row_names_the_panel(self):
        head = parse(self.render({}))["root"][0]
        self.assertEqual((head.desc, "header=1" in head.meta, "title=1" in head.meta), ("Settings", True, True))

    def test_no_header_leaves_out_the_title(self):
        self.render({})
        self.assertNotIn("title=1", st.render(header_on=False))

    def test_every_checkout_is_a_submenu_item(self):
        """A comma in an item name splits the csv line and loses the submenu."""
        text = self.render({})
        wanted = set(re.findall(r"\^checkout\((\w+)\)", text))
        got = {i.submenu for items in parse(text).values() for i in items if i.submenu}
        self.assertEqual(wanted - got, set())

    def test_submenus_have_a_back_line(self):
        menus = parse(self.render({}))
        self.assertEqual(self.items(self.render({}), "barclock")["<<< back"].cmd, "mbwl-settings --do true --tag bar")
        self.assertEqual(self.items(self.render({}), "barborder")["<<< back"].cmd, "mbwl-settings --do true --tag bar")
        self.assertEqual(self.items(self.render({}), "bar")["<<< back"].cmd, "mbwl-settings --do true --tag root")
        self.assertNotIn("<<< back", {i.desc for i in menus["root"]})
        for tag, parent in (("barwallpaper", "barbuttons"), ("bartray", "barbuttons"), ("bartraysize", "icons"), ("menuiconsize", "icons"), ("icons", "root"), ("trayicons", "bartray"), ("barbuttons", "bar"), ("barposition", "barbasics"), ("tasks", "barbuttons"), ("barpager", "barbuttons"), ("barstyle", "bar")):
            self.assertEqual(self.items(self.render({}), tag)["<<< back"].cmd, f"mbwl-settings --do true --tag {parent}")

    def test_button_switches(self):
        rows = self.items(self.render({"taskbar": "true", "tray": "false"}), "barbuttons")
        self.assertEqual(rows["◉ Running apps"].submenu, "tasks")
        self.assertIn("mbwl-bar taskbar toggle", rows["◉ Running apps"].workdir)
        self.assertIn("mbwl-bar tray toggle", rows["○ System tray"].workdir)
        self.assertTrue(all("toggle=1" in i.meta for d, i in rows.items() if d != "<<< back"))

    def test_menu_look_markers(self):
        items = {i.desc: i for i in parse(self.render({}))["menuiconsize"] if i.kind == "item"}
        self.assertIn("◉ No icons", items)

    def test_frame_colors_have_a_dot_in_their_color(self):
        items = [i for i in parse(self.render({}))["framecolor"] if i.kind == "item" and i.desc != "<<< back"]
        self.assertEqual(len(items), 3)
        for item in items:
            self.assertRegex(item.desc, r"^[◉○] <span foreground='#[0-9a-fA-F]{6}'>●</span> ")

    def test_value_markers(self):
        items = self.items(self.render({"task_text": "true", "layer": "bottom", "clock_format": "%a %H:%M", "border_width": "1"}))
        tasks = {i.desc: i for i in parse(self.render({"task_text": "true", "task_width": "200", "widget_spacing": "4"}))["tasks"] if i.kind == "item"}
        self.assertIn("◉ Titles next to the icons", tasks)
        self.assertIn("task_text=false", tasks["◉ Titles next to the icons"].cmd)
        self.assertIn("◉ Wide", tasks)
        self.assertIn("◉ Normal", tasks)
        text = self.render({"clock_format": "%a %H:%M", "border_width": "1", "width": "90", "thickness": "44"})
        clock = self.items(text, "barclock")
        self.assertIn("◉ Weekday and time", clock)
        self.assertIn("○ Time", clock)
        self.assertIn("◉ Thin border", self.items(text, "barborder"))
        self.assertIn("◉ 90%", self.items(text, "barwidth"))
        self.assertIn("◉ Large", self.items(text, "barsize"))
        position = self.items(self.render({"layer": "bottom"}), "barposition")
        self.assertIn("◉ Below windows", position)
        self.assertIn("○ Above windows", position)

    def test_pager_label_markers(self):
        items = self.items(self.render({"pager_label": "dot"}), "barpager")
        self.assertIn("◉ Dots", items)
        self.assertIn("○ Icons", items)

    def test_one_tag_for_a_context_menu(self):
        self.render({})
        menus = parse(st.render(only="barclock"))
        self.assertEqual(set(menus) - {"root"}, {"barclock"})
        descs = {i.desc for i in menus["barclock"]}
        self.assertTrue(any("Weekday and time" in d for d in descs))
        self.assertNotIn("<<< back", descs)  # no parent in a context menu
        self.assertEqual(st.render(only="nonsense"), "")
        self.assertNotIn("^checkout(", st.render(only="barclock"))  # a submenu is not in the output of a single tag

    def test_colorize_panel(self):
        import tempfile
        from unittest import mock
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        patch = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp})
        patch.start()
        self.addCleanup(patch.stop)
        mp = st.mbwl_profile
        mp.save("Night Owl", {"bg": "#000000", "bg_alt": "#111111", "fg": "#eeeeee", "accent": "#ff0000", "accent_fg": "#000000", "border": "#222222"})
        mp.save("red", mp.load("Night Owl"))
        mp.use("cava", "Night Owl")
        open(os.path.join(mp.profile_dir(), "broken.profile"), "w").write("bg=#000000\n")
        self.render({})
        text = st.render()
        menus = parse(text)
        cava = [i for i in menus["tool_cava"] if i.kind == "item" and "Night Owl" in i.desc]
        self.assertTrue(cava[0].desc.startswith(st.ON))
        self.assertIn("mbwl-profile use cava 'Night Owl'", cava[0].cmd)
        self.assertIn("mbwl-profile use all 'Night Owl'", {i.desc: i for i in menus["prof0"]}["Use for all tools"].cmd)
        self.assertIn("mbwl-profile pick 'Night Owl' accent screen", {i.desc: i for i in menus["prof0accent"]}["Pick from the screen"].cmd)
        wanted = set(re.findall(r"\^checkout\((\w+)\)", text))
        self.assertEqual(wanted - {i.submenu for items in menus.values() for i in items if i.submenu}, set())

    def test_wallpaper_styles_mark_the_current_one(self):
        import tempfile
        from unittest import mock
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        patch = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp})
        patch.start()
        self.addCleanup(patch.stop)
        st.mbwl_conf.save("colors", {"style": "vibrant"})
        self.render({})
        items = {i.desc: i for i in parse(st.render())["colors"] if i.kind == "item"}
        on = [d for d in items if d.startswith(st.ON) and "mbwl-colors style" in items[d].cmd]
        self.assertEqual([items[d].cmd.count("style vibrant") for d in on], [1])
        auto = [d for d in items if "autotheme toggle" in items[d].cmd]
        self.assertEqual(len(auto), 1)
        self.assertTrue(auto[0].startswith(st.ON))

    def test_workspace_icon_menu(self):
        outputs = {("mbwl-workspaces", "list"): "1\nWeb\n", ("mbwl-workspaces", "icons"): '{"1": "❶", "Web": "⊕"}'}
        st.LISTS = [os.path.join(root, "lists", "settings.csv")]
        st.output = lambda *cmd: outputs.get(cmd, "")
        st.status = lambda tool: {}
        st.header = lambda: ""
        menus = parse(st.render())
        self.assertIn("wsicons", menus)
        picks = {i.desc: i for i in menus["wsicon2"] if i.kind == "item"}
        self.assertIn("◉ ⊕  Web", picks)
        self.assertIn("○ ✉\ufe0e  Mail", picks)
        self.assertIn("mbwl-workspaces icon 2 ✉\ufe0e", picks["○ ✉\ufe0e  Mail"].cmd)
        self.assertEqual(len([k for k in picks if k.startswith(("◉", "○")) and "Default" not in k]), 7)
        self.assertIn("○ Default", picks)

    def test_clock_command_keeps_format_and_quotes(self):
        items = self.items(self.render({}), "barclock")
        self.assertIn("'clock_format=%a %d %b %H:%M'", items["○ Date and time"].cmd)


if __name__ == "__main__":
    unittest.main()
