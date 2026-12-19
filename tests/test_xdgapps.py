import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib", "mbwl-menu"))
from mbwl_menu import xdgapps  # noqa: E402

ENTRY = "[Desktop Entry]\nType=Application\nName={name}\nExec={exec}\nIcon=x\nCategories={cats}\n{extra}"


class AppsTest(unittest.TestCase):
    def test_categories_and_hidden(self):
        with tempfile.TemporaryDirectory() as d:
            app = os.path.join(d, "applications")
            os.makedirs(app)
            for fn, name, cats, extra in [("a.desktop", "Alpha", "Utility;", ""),
                                          ("b.desktop", "Beta", "Network;", "NoDisplay=true\n"),
                                          ("c.desktop", "Gamma", "Network;", "Terminal=true\n")]:
                with open(os.path.join(app, fn), "w") as fh:
                    fh.write(ENTRY.format(name=name, exec=name.lower() + " %U", cats=cats, extra=extra))
            old = os.environ.get("XDG_DATA_DIRS"), os.environ.get("XDG_DATA_HOME")
            os.environ["XDG_DATA_DIRS"], os.environ["XDG_DATA_HOME"] = d, d + "/none"
            try:
                menus = {}
                xdgapps.build(menus)
            finally:
                for k, v in zip(("XDG_DATA_DIRS", "XDG_DATA_HOME"), old):
                    os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        self.assertEqual([i.desc for i in menus["lx-apps"]], ["Accessories", "Internet"])
        self.assertEqual([i.desc for i in menus["lx-apps-internet"]], ["Gamma"])
        self.assertTrue(menus["lx-apps-internet"][0].term)
        self.assertEqual(menus["lx-apps-accessories"][0].cmd, "alpha")

    def test_inline_replaces_the_applications_item(self):
        from mbwl_menu.csvparse import Item
        menus = {"root": [Item(desc="Term"), Item(desc="Applications", submenu="lx-apps"), Item(desc="Exit")],
                 "lx-apps": [Item(desc="Internet", submenu="lx-apps-internet")]}
        xdgapps.inline(menus)
        self.assertEqual([i.desc for i in menus["root"]], ["Term", "Internet", "Exit"])


if __name__ == "__main__":
    unittest.main()
