import importlib.machinery
import importlib.util
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

root = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(root, "lib", "mbwl-menu"))
from mbwl_menu import config  # noqa: E402

tmp = tempfile.mkdtemp()
path = os.path.join(root, "lib", "scripts", "mbwl-menucfg")
spec = importlib.util.spec_from_loader("mbwl_menucfg", importlib.machinery.SourceFileLoader("mbwl_menucfg", path))
mc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mc)
CONF = os.path.join(tmp, "musbox", "mbwl.conf")


def setUpModule():
    global old
    old = os.environ.get("XDG_CONFIG_HOME")
    os.environ["XDG_CONFIG_HOME"] = tmp


def tearDownModule():
    os.environ.pop("XDG_CONFIG_HOME", None) if old is None else os.environ.update(XDG_CONFIG_HOME=old)
    shutil.rmtree(tmp, ignore_errors=True)


class MenuCfgTest(unittest.TestCase):
    def setUp(self):
        if os.path.exists(CONF):
            os.remove(CONF)

    def test_set_keeps_only_changes(self):
        mc.main(["set", "icon_size=0", "font_size=14"])
        text = open(CONF).read()
        self.assertIn("icon_size = 0", text)
        self.assertNotIn("menu_width", text)
        mc.main(["set", "icon_size=20"])
        self.assertIn("icon_size = 20", open(CONF).read())  # a default choice still overrides mbwl-menurc
        self.assertEqual(mc.load()["font_size"], "14")

    def test_rejects(self):
        for arg in ("icon_size=99", "icon_size=-1", "font_size=x", "nope=1", 'font=a"b'):
            with self.assertRaises(SystemExit):
                mc.main(["set", arg])

    def test_bad_hand_edit_is_ignored(self):
        os.makedirs(os.path.dirname(CONF), exist_ok=True)
        open(CONF, "w").write("[menu]\nicon_size = lots\nmenu_border = 0\n")
        self.assertEqual((mc.load()["icon_size"], mc.load()["menu_border"]), ("20", "0"))

    def test_menu_reads_conf(self):
        mc.main(["set", "icon_size=0", "font_size=16", "font=Noto Sans", "menu_border=0"])
        cfg = config.load(None)
        config.apply_conf(cfg, CONF)
        self.assertEqual((cfg["icon_size"], cfg["menu_border"], cfg["font"]), ("0", "0", "Noto Sans 16px"))

    def test_menu_ignores_garbage(self):
        os.makedirs(os.path.dirname(CONF), exist_ok=True)
        open(CONF, "w").write("[menu]\nicon_size = x\nfont_size = big\n")
        cfg = config.load(None)
        config.apply_conf(cfg, CONF)
        self.assertEqual((cfg["icon_size"], cfg["font"]), ("20", "Ubuntu 12px"))

    def test_new_keys(self):
        mc.main(["set", "title_font=Noto Sans", "title_size=14", "search=false"])
        cfg = config.load(None)
        config.apply_conf(cfg, CONF)
        self.assertEqual((cfg["title_font"], cfg["title_size"], cfg["search"]), ("Noto Sans", "14", "false"))
        for arg in ("title_size=30", "title_size=5", "search=maybe", "pc_bg=red", "profile=nord"):
            with self.assertRaises(SystemExit):
                mc.main(["set", arg])

    def test_apps_and_panel_width(self):
        mc.main(["toggle", "apps_in_submenu"])
        mc.main(["set", "panel_width=340"])
        cfg = config.load(None)
        config.apply_conf(cfg, CONF)
        self.assertEqual((cfg["apps_in_submenu"], cfg["panel_width"]), ("false", "340"))
        mc.main(["set", "panel_height=top"])
        cfg = config.load(None)
        config.apply_conf(cfg, CONF)
        self.assertEqual(cfg["panel_height"], "top")
        with self.assertRaises(SystemExit):
            mc.main(["set", "panel_height=middle"])
        mc.main(["set", "panel_width="])
        self.assertEqual(mc.load()["panel_width"], "")
        with self.assertRaises(SystemExit):
            mc.main(["set", "panel_width=50"])

    def test_profile_name_is_checked(self):
        with self.assertRaises(SystemExit):
            mc.main(["profile", "../../tmp/x"])

    def test_frame_color(self):
        colors = os.path.join(tmp, "colors.conf")
        open(colors, "w").write("bg=#111111\nborder=#222222\nfg=#eeeeee\naccent=#ff0000\naccent_fg=#000000\n")
        for choice, want in (("", "#222222"), ("accent", "#ff0000"), ("fg", "#eeeeee")):
            mc.main(["set", f"frame_color={choice}"])
            cfg = config.load(None)
            config.apply_conf(cfg, CONF)
            config.apply_colors(cfg, colors)
            self.assertEqual(cfg["color_menu_border"], f"{want} 100")
        with self.assertRaises(SystemExit):
            mc.main(["set", "frame_color=red"])

    def test_grow_defaults_on_and_toggles(self):
        self.assertEqual(mc.load()["grow"], "true")
        mc.main(["toggle", "grow"])
        cfg = config.load(None)
        config.apply_conf(cfg, CONF)
        self.assertEqual(cfg["grow"], "false")

    def test_icon_theme_list_is_the_mabox_selection(self):
        self.assertTrue(set(mc.icon_themes()) <= set(mc.ICON_THEMES))

    def test_missing_icon_sets_offer_an_install(self):
        with mock.patch.object(mc.shutil, "which", return_value="/usr/bin/pacman"):
            with mock.patch.object(mc, "icon_themes", return_value=["Papirus"]):
                out = mc.icon_installs()
            self.assertIn("pacman -S --needed numix-circle-icon-theme", out)
            self.assertEqual(out.count("sardi-icons"), 1)
            self.assertNotIn("papirus", out)
            with mock.patch.object(mc, "icon_themes", return_value=["Papirus", "Sardi-Flat"]):
                self.assertNotIn("sardi", mc.icon_installs())
        with mock.patch.object(mc.shutil, "which", return_value=None):
            self.assertEqual(mc.icon_installs(), "")

    def test_icon_theme_menu_parses(self):
        from io import StringIO
        from contextlib import redirect_stdout
        from mbwl_menu.csvparse import parse
        buf = StringIO()
        with mock.patch.object(mc.shutil, "which", return_value="/usr/bin/pacman"), \
                mock.patch.object(mc, "desktop_theme", return_value="Papirus"), mock.patch.object(mc, "preview", return_value="folder"), \
                mock.patch.object(mc, "icon_themes", return_value=["Papirus"]), redirect_stdout(buf):
            mc.main(["--icon-themes"])
        items = [i for i in parse(buf.getvalue())["root"] if i.kind == "item"]
        names = [i.desc for i in items]
        self.assertEqual(names[0], "◉ Papirus")
        install = next(i for i in items if i.desc == "Install Sardi icons")
        self.assertEqual(install.cmd, "mbwl-settings --do \"mbwl-term -e sh -c 'sudo pacman -S --needed sardi-icons; read -r'\" --tag icons")

    def test_theme_icons_in_menus(self):
        mc.main(["set", "menu_icons=solar"])
        cfg = config.load(None)
        config.apply_conf(cfg, CONF)
        self.assertEqual(cfg["menu_icons"], "solar")

    def test_add_and_remove_an_icon_theme(self):
        with tempfile.TemporaryDirectory() as tmp:
            theme = os.path.join(tmp, "src", "Tela")
            os.makedirs(theme)
            open(os.path.join(theme, "index.theme"), "w").close()
            env = {"XDG_DATA_HOME": os.path.join(tmp, "data"), "XDG_CONFIG_HOME": os.path.join(tmp, "config"),
                   "XDG_DATA_DIRS": os.path.join(tmp, "system")}
            with mock.patch.dict(os.environ, env), mock.patch.object(mc.shutil, "which", return_value=None), \
                    mock.patch.object(mc.subprocess, "run"):
                with mock.patch.object(mc, "yad", return_value=theme):
                    mc.main(["add-icon-theme"])
                self.assertEqual(os.readlink(os.path.join(tmp, "data", "icons", "Tela")), theme)
                self.assertEqual((mc.load()["icon_custom"], mc.desktop_theme()), ("Tela", "Tela"))
                moved = os.path.join(tmp, "new", "Tela")
                os.renames(theme, moved)
                with mock.patch.object(mc, "yad", return_value=moved):
                    mc.main(["add-icon-theme"])
                self.assertEqual(os.readlink(os.path.join(tmp, "data", "icons", "Tela")), moved)
                mc.main(["remove-icon-theme", "Tela"])
                self.assertEqual(mc.load()["icon_custom"], "")

    def test_desktop_theme_keeps_the_other_gtk_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp}), mock.patch.object(mc.shutil, "which", return_value=None):
                os.makedirs(os.path.join(tmp, "gtk-3.0"))
                with open(mc.gtk_ini("3.0"), "w") as fh:
                    fh.write("[Settings]\ngtk-theme-name=X\ngtk-icon-theme-name=Old\n")
                mc.set_desktop_theme("New")
                with open(mc.gtk_ini("3.0")) as fh:
                    self.assertEqual(fh.read(), "[Settings]\ngtk-theme-name=X\ngtk-icon-theme-name=New\n")
                with open(mc.gtk_ini("4.0")) as fh:
                    self.assertEqual(fh.read(), "[Settings]\ngtk-icon-theme-name=New\n")

    def test_toggle_search(self):
        mc.main(["toggle", "search"])
        self.assertEqual(mc.load()["search"], "false")
        mc.main(["toggle", "search"])
        self.assertEqual(mc.load()["search"], "true")

    def test_profile_overrides_desktop_colors(self):
        mc.main(["set", "font_size=14"])
        mc.mbwl_profile.save("nord", mc.mbwl_profile.from_palette("nord"))
        mc.main(["profile", "nord"])
        cfg = config.load(None)
        config.apply_conf(cfg, CONF)
        config.apply_colors(cfg, os.path.join(tmp, "none"))
        self.assertTrue(cfg["color_menu_bg"].startswith("#2e3440"))
        mc.main(["profile", "follow"])
        self.assertEqual(mc.load()["font_size"], "14")
        self.assertEqual(mc.load()["profile"], "")
        cfg = config.load(None)
        config.apply_conf(cfg, CONF)
        self.assertNotIn("profile", cfg)

    def test_unknown_profile_is_refused_and_a_deleted_one_drops_its_colors(self):
        with self.assertRaises(SystemExit):
            mc.main(["profile", "nope"])
        mc.mbwl_profile.save("tmpred", mc.mbwl_profile.from_palette("nord"))
        mc.main(["profile", "tmpred"])
        self.assertEqual(mc.load()["profile"], "tmpred")
        mc.mbwl_profile.delete("tmpred")
        mc.main(["apply"])
        self.assertEqual(mc.load()["profile"], "")

    def test_reset(self):
        mc.main(["set", "icon_size=0"])
        mc.main(["reset"])
        self.assertEqual(mc.load()["icon_size"], "20")
        self.assertNotIn("[menu]", open(CONF).read())

    def test_multi_word_font_keeps_its_name(self):
        for font, want in (("Noto Sans", "Noto Sans 14px"), ("Noto Sans 11px", "Noto Sans 14px"), ("Ubuntu 12px", "Ubuntu 14px")):
            os.makedirs(os.path.dirname(CONF), exist_ok=True)
            open(CONF, "w").write("[menu]\nfont_size = 14\n")
            cfg = {**config.DEFAULTS, "font": font}
            config.apply_conf(cfg, CONF)
            self.assertEqual(cfg["font"], want)

    def test_menu_ignores_out_of_range(self):
        os.makedirs(os.path.dirname(CONF), exist_ok=True)
        open(CONF, "w").write("[menu]\nmenu_width = 5\nicon_size = 99999\n")
        cfg = config.load(None)
        config.apply_conf(cfg, CONF)
        self.assertEqual((cfg["menu_width"], cfg["icon_size"]), ("220", "20"))


if __name__ == "__main__":
    unittest.main()
