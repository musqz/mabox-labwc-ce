import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib", "scripts"))
import mbwl_conf  # noqa: E402
import mbwl_profile as P  # noqa: E402

RED = {"bg": "#110000", "bg_alt": "#220000", "fg": "#ffeeee", "accent": "#ff0000", "accent_fg": "#000000", "border": "#440000"}


class ProfileTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        old = os.environ.get("XDG_CONFIG_HOME")
        self.addCleanup(lambda: os.environ.pop("XDG_CONFIG_HOME") if old is None else os.environ.update(XDG_CONFIG_HOME=old))
        os.environ["XDG_CONFIG_HOME"] = self.tmp
        os.makedirs(mbwl_conf.cfg_dir())
        self.addCleanup(shutil.rmtree, self.tmp)

    def desktop(self, text="bg=#000001\nfg=#ffffff\naccent=#00ff00\n"):
        open(os.path.join(mbwl_conf.cfg_dir(), "colors.conf"), "w").write("source=wallpaper\n" + text)

    def test_save_and_load_round_trip(self):
        P.save("red", RED)
        self.assertEqual(P.load("red"), RED)
        self.assertEqual(P.names(), ["red"])

    def test_bad_names_and_incomplete_colors_are_refused(self):
        for bad in ("", "../x", "a/b", "follow", " pad", "x" * 41):
            with self.assertRaises(P.ProfileError, msg=bad):
                P.save(bad, RED)
        with self.assertRaises(P.ProfileError):
            P.save("half", {"bg": "#000000"})
        with self.assertRaises(P.ProfileError):
            P.save("bad", {**RED, "fg": "red"})

    def test_a_tool_follows_the_desktop_by_default(self):
        self.desktop()
        self.assertEqual(P.colors_for("cava")["accent"], "#00ff00")
        self.assertEqual(P.colors_for("cava")["border"], P.FALLBACK["border"])

    def test_an_assigned_profile_wins_for_that_tool_only(self):
        self.desktop()
        P.save("red", RED)
        P.use("cava", "red")
        self.assertEqual(P.colors_for("cava"), RED)
        self.assertEqual(P.colors_for("bar")["accent"], "#00ff00")

    def test_a_missing_profile_falls_back_to_the_desktop(self):
        self.desktop()
        mbwl_conf.save("colorize", {"menu": "gone"})
        self.assertEqual(P.colors_for("menu")["accent"], "#00ff00")

    def test_use_refuses_unknown_tool_and_profile(self):
        with self.assertRaises(P.ProfileError):
            P.use("cava", "nope")
        P.save("red", RED)
        with self.assertRaises(P.ProfileError):
            P.use("vim", "red")
        P.use("cava", "red")
        P.use("cava", "follow")
        self.assertEqual(P.assigned("cava"), "follow")

    def test_use_all_sets_every_tool_and_keeps_other_sections(self):
        mbwl_conf.save("bar", {"edge": "top"})
        P.save("red", RED)
        P.use_all("red")
        self.assertEqual({t: P.assigned(t) for t in P.TOOLS}, {t: "red" for t in P.TOOLS})
        self.assertEqual(mbwl_conf.get("bar", "edge", ""), "top")

    def test_rename_moves_the_assignments(self):
        P.save("red", RED)
        P.use("menu", "red")
        P.rename("red", "crimson")
        self.assertEqual(P.names(), ["crimson"])
        self.assertEqual(P.assigned("menu"), "crimson")
        P.save("red", RED)
        with self.assertRaises(P.ProfileError):
            P.rename("red", "crimson")

    def test_delete_makes_its_tools_follow_again(self):
        P.save("red", RED)
        P.use("menu", "red")
        P.delete("red")
        self.assertEqual(P.names(), [])
        self.assertEqual(P.assigned("menu"), "follow")

    def test_set_role_changes_one_color(self):
        P.save("red", RED)
        P.set_role("red", "accent", "#00FF00")
        self.assertEqual(P.load("red")["accent"], "#00ff00")
        with self.assertRaises(P.ProfileError):
            P.set_role("red", "nope", "#000000")

    def test_from_palette_has_all_roles(self):
        pal = P.from_palette("tokyo-night")
        self.assertEqual(sorted(pal), sorted(P.ROLES))
        P.save("tn", pal)

    def test_a_file_with_missing_roles_is_not_a_profile(self):
        os.makedirs(P.profile_dir())
        open(os.path.join(P.profile_dir(), "half.profile"), "w").write("bg=#000000\n")
        with self.assertRaises(P.ProfileError):
            P.load("half")


class FormTest(unittest.TestCase):
    def setUp(self):
        import importlib.machinery
        import importlib.util
        from unittest import mock
        path = os.path.join(os.path.dirname(__file__), "..", "lib", "scripts", "mbwl-profile")
        spec = importlib.util.spec_from_loader("mbwl_profile_cli", importlib.machinery.SourceFileLoader("mbwl_profile_cli", path))
        self.cli = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.cli)
        self.mock = mock

    def run_form(self, rc, out):
        res = self.mock.Mock(returncode=rc, stdout=out)
        with self.mock.patch.object(self.cli.subprocess, "run", return_value=res):
            return self.cli.form("x", RED)

    def test_a_bad_name_is_refused_before_the_dialog(self):
        self.cli.ask = lambda *a, **k: "a/b"
        with self.mock.patch.object(self.cli, "form") as form, self.assertRaises(P.ProfileError):
            self.cli.new("color", "")
        form.assert_not_called()

    def test_to_hex(self):
        self.assertEqual(self.cli.to_hex("#AABBCC"), "#aabbcc")
        self.assertEqual(self.cli.to_hex("rgb(255,0,16)"), "#ff0010")
        self.assertEqual(self.cli.to_hex(""), "")

    def test_save_returns_the_colors_and_close_returns_none(self):
        out = "|".join(["#111111", "#222222", "#333333", "#444444", "#555555", "rgb(1,2,3)"]) + "|\n"
        got = self.run_form(0, out)
        self.assertEqual((got["bg"], got["border"]), ("#111111", "#010203"))
        self.assertIsNone(self.run_form(1, ""))
        self.assertIsNone(self.run_form(0, "#111111|"))


if __name__ == "__main__":
    unittest.main()
