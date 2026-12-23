import importlib.machinery
import importlib.util
import os
import shutil
import stat
import sys
import tempfile
import time
import unittest
from unittest import mock

tmp = tempfile.mkdtemp()
os.environ["XDG_CONFIG_HOME"] = os.path.join(tmp, "config")
path = os.path.join(os.path.dirname(__file__), "..", "lib", "scripts", "mbwl_conky.py")
spec = importlib.util.spec_from_loader("mbwl_conky", importlib.machinery.SourceFileLoader("mbwl_conky", path))
ck = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ck)

MENUS = os.path.join(ck.CONKY_DIR, "menuscripts")


def popen(calls):
    return mock.patch.object(ck.subprocess, "Popen", lambda cmd, **kw: calls.append(cmd))


class ManagerTest(unittest.TestCase):
    def setUp(self):
        os.makedirs(ck.CONKY_DIR, exist_ok=True)
        self.files = [os.path.join(ck.CONKY_DIR, n + "_mbcolor.conkyrc") for n in ("Alpha", "Beta_two")]
        for f in self.files:
            open(f, "w").write("conky.config = {\n};\n")
        open(ck.SESSION, "w").write("conky -c ~/.config/conky/Alpha_mbcolor.conkyrc & sleep .5\n")

    def tearDown(self):
        for f in self.files + [ck.SESSION]:
            if os.path.exists(f):
                os.remove(f)

    def test_csv_marks_running_conkies(self):
        with mock.patch.object(ck, "running_configs", lambda: [self.files[0]]):
            out = ck.manager_csv().splitlines()
        self.assertIn("\u2611  Alpha,mbwl-conky manage stop " + self.files[0] + ",,,toggle=1", out)
        self.assertIn("\u2610  Beta two,mbwl-conky manage start " + self.files[1] + ",,,toggle=1", out)

    def test_menu_parses(self):
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib", "mbwl-menu"))
        from mbwl_menu.csvparse import ROOT, parse
        warnings = []
        items = parse(ck.manager_csv(), warn=warnings.append)[ROOT]
        self.assertEqual(warnings, [])
        for it in items:
            self.assertTrue(it.kind == "sep" or it.cmd.startswith("mbwl-conky manage"), it)

    def test_start_adds_to_the_session_and_stop_removes(self):
        calls = []
        with mock.patch.object(ck, "pin_head"), popen(calls):
            ck.start_one(self.files[1])
            ck.start_one(self.files[1])
        self.assertEqual(calls, [["conky", "-c", self.files[1]]] * 2)
        lines = ck.session_lines()
        self.assertEqual(len([l for l in lines if "Beta_two" in l]), 1)
        self.assertEqual(len(lines), 2)
        with mock.patch.object(ck.subprocess, "run"):
            ck.stop_one(self.files[0])
        self.assertEqual([l for l in ck.session_lines() if "Alpha" in l], [])

    def test_a_choice_shows_the_menu_again(self):
        calls = []
        with mock.patch.object(ck, "pin_head"), popen(calls):
            ck.manage(["start", self.files[1]])
        self.assertEqual(calls[-1][:2], ["sh", "-c"])
        self.assertIn("manager-csv", calls[-1][2])


class ConkyTest(unittest.TestCase):
    def setUp(self):
        os.makedirs(MENUS, exist_ok=True)
        self.cfg = os.path.join(ck.CONKY_DIR, "demo_mbcolor.conkyrc")
        open(self.cfg, "w").close()

    def tearDown(self):
        for f in os.listdir(MENUS):
            os.remove(os.path.join(MENUS, f))
        os.remove(self.cfg)
        conf = os.path.join(os.environ["XDG_CONFIG_HOME"], "musbox", "mbwl.conf")
        if os.path.exists(conf):
            os.remove(conf)

    def pointer(self, shell, xprop):
        def fake(*cmd):
            return shell if cmd[0] == "xdotool" else xprop
        return mock.patch.object(ck, "run", fake)

    def test_name_stops_at_mb(self):
        self.assertEqual(ck.name_of("/x/Mabox_logo_SVG_mbcolor.conkyrc"), "Mabox_logo_SVG")
        self.assertEqual(ck.name_of("/x/quoter.conkyrc"), "quoter")

    def test_config_of_the_window_under_the_pointer(self):
        with self.pointer("X=1\nY=2\nWINDOW=42\n", 'WM_COMMAND(STRING) = { "conky", "-c", "%s" }\n' % self.cfg):
            self.assertEqual(ck.config_under_pointer(), self.cfg)

    def test_not_a_conky(self):
        for xprop in ("WM_COMMAND:  not found.\n", 'WM_COMMAND(STRING) = { "firefox", "-c", "%s" }\n' % self.cfg,
                      'WM_COMMAND(STRING) = { "conky", "-c", "/missing.conkyrc" }\n', 'WM_COMMAND(STRING) = { "conky" }\n'):
            with self.pointer("WINDOW=42\n", xprop):
                self.assertEqual(ck.config_under_pointer(), "", xprop)
        with self.pointer("", ""):
            self.assertEqual(ck.config_under_pointer(), "")

    def test_left_runs_the_menuscript(self):
        script = os.path.join(MENUS, "demo")
        with open(script, "w") as f:
            f.write("#!/bin/sh\n")
        os.chmod(script, os.stat(script).st_mode | stat.S_IXUSR)
        calls = []
        with popen(calls):
            ck.left_click(self.cfg)
        self.assertEqual(calls, [[script, "left"]])

    def test_left_opens_the_csv_menu(self):
        csv = os.path.join(MENUS, "demo.csv")
        with open(csv, "w") as f:
            f.write("# comment\n\nOne,one\nTwo,two\n")
        calls = []
        with popen(calls):
            ck.left_click(self.cfg)
        self.assertEqual(calls, [["mbwl-menu", "--at-pointer", "--csv", csv]])

    def test_left_one_line_runs_it(self):
        with open(os.path.join(MENUS, "demo.csv"), "w") as f:
            f.write("Only,echo hi, there\n")
        calls = []
        with popen(calls):
            ck.left_click(self.cfg)
        self.assertEqual(calls, [["sh", "-c", "echo hi, there"]])

    def test_left_one_line_without_a_command(self):
        with open(os.path.join(MENUS, "demo.csv"), "w") as f:
            f.write("^sep(Only a label)\n")
        calls = []
        with popen(calls):
            ck.left_click(self.cfg)
        self.assertEqual(calls, [])

    def test_left_does_not_run_a_program_of_that_name(self):
        calls = []
        with popen(calls):
            ck.left_click(os.path.join(ck.CONKY_DIR, "date_mbcolor.conkyrc"))
        self.assertEqual(calls, [])

    def test_left_nothing_to_do(self):
        with open(os.path.join(MENUS, "demo.csv"), "w") as f:
            f.write("# only comments\n")
        calls = []
        with popen(calls):
            ck.left_click(self.cfg)
        self.assertEqual(calls, [])

    def test_left_off(self):
        with open(os.path.join(MENUS, "demo.csv"), "w") as f:
            f.write("One,one\nTwo,two\n")
        os.makedirs(os.path.join(os.environ["XDG_CONFIG_HOME"], "musbox"), exist_ok=True)
        with open(os.path.join(os.environ["XDG_CONFIG_HOME"], "musbox", "mbwl.conf"), "w") as f:
            f.write("[conky]\nleftclick = off\n")
        calls = []
        with popen(calls):
            ck.left_click(self.cfg)
        self.assertEqual(calls, [])

    def test_toggle_stops_running_conkies(self):
        calls = []

        def fake_run(cmd, **kw):
            calls.append(cmd[0])
            return mock.Mock(returncode=0)
        with mock.patch.object(ck.subprocess, "run", fake_run):
            ck.toggle()
        self.assertEqual(calls, ["pgrep", "pkill"])

    def test_toggle_starts_the_session(self):
        session = os.path.join(ck.CONKY_DIR, "conky-sessionfile")
        open(session, "w").close()
        self.addCleanup(os.remove, session)
        calls = []
        with popen(calls), mock.patch.object(ck.subprocess, "run", lambda cmd, **kw: mock.Mock(returncode=1)):
            ck.toggle()
        self.assertEqual(calls, [["sh", "-c", ck.mbwl_conf.START_SESSION, "sh", session]])

    def test_session_start_shortens_only_the_generated_pauses(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        out = os.path.join(d, "out")
        session = os.path.join(d, "s")
        with open(session, "w") as fh:
            fh.write(f"echo a >> {out} & sleep .5\necho b >> {out}; sleep 1.2\necho $0 >> {out}\n")
        t = time.time()
        ck.subprocess.run(["sh", "-c", ck.mbwl_conf.START_SESSION, "sh", session], check=True)
        self.assertGreater(time.time() - t, 1.1)
        self.assertEqual(open(out).read().split(), ["a", "b", session])


SAMPLE = """conky.config = {

	own_window_transparent = false,
	own_window_colour = '#142c2c',
	default_color = '#f8f8ff',
	color1 = '#309552',
    alignment = 'top_right',
	gap_x = 30,
	gap_y = 60,
	font = 'Droid Sans:size=11',
	draw_shades = false,
	draw_outline = false,
	draw_borders = true,
	stippled_borders = 0,
	border_inner_margin = 9,
	border_outer_margin = 1,
	border_width = 2,
};

conky.text = [[
font = 'Not this one',
]]
"""


CLOCK = """conky.config = {
    template0 = [[%H:%M]],
    template1 = [[%A %B %d]],
    template2 = [[Noto Sans]],
    template4 = [[64]],
    template5 = [[32]],
    template6 = [[16]],
};

conky.text = [[
${font ${template2}:size=${template4}}${time ${template0}}
]];
"""

NETWORK = """conky.config = {
    default_color = '#fff',
};

conky.text = [[
${color0}Device ${alignr}${color1}enp0s3
${color0}IP ${alignr}${color1}${addr enp0s3}
${downspeed enp0s3} ${upspeedgraph enp0s3 30,100 -t} enp0s3x
]];
"""


class SettingsTest(unittest.TestCase):
    def setUp(self):
        self.cfg = os.path.join(tempfile.mkdtemp(), "demo_mbcolor.conkyrc")
        with open(self.cfg, "w") as f:
            f.write(SAMPLE)

    def test_get(self):
        self.assertEqual(ck.conf_get(self.cfg, "alignment"), "top_right")
        self.assertEqual(ck.conf_get(self.cfg, "gap_x"), "30")
        self.assertEqual(ck.conf_get(self.cfg, "missing"), "")

    def test_set_replaces_only_the_config_line(self):
        ck.conf_set(self.cfg, "font", "Ubuntu:size=9", quote=True)
        self.assertEqual(ck.conf_get(self.cfg, "font"), "Ubuntu:size=9")
        self.assertIn("font = 'Not this one',", open(self.cfg).read())

    def test_set_adds_a_missing_key(self):
        ck.conf_set(self.cfg, "xinerama_head", "1")
        self.assertEqual(ck.conf_get(self.cfg, "xinerama_head"), "1")
        self.assertLess(open(self.cfg).read().index("xinerama_head"), open(self.cfg).read().index("alignment"))

    @mock.patch.object(ck, "bar_reserve", lambda *a: 0)
    def test_position_resets_the_gaps(self):
        ck.set_position(self.cfg, "middle_middle")
        self.assertEqual([ck.conf_get(self.cfg, k) for k in ("alignment", "gap_x", "gap_y")], ["middle_middle", "0", "0"])
        ck.set_position(self.cfg, "top_left")
        self.assertEqual([ck.conf_get(self.cfg, k) for k in ("gap_x", "gap_y")], ["30", "60"])

    def test_position_by_click(self):
        with mock.patch.object(ck, "restart_one"), mock.patch.object(ck, "pick_point", lambda: "120 340\n"), \
                mock.patch.object(ck, "run", lambda *a: " 0: +A 1920/1x1080/1+0+0  A\n"):
            ck.apply_action(["pos", self.cfg, "click"])
        self.assertEqual([ck.conf_get(self.cfg, k) for k in ("alignment", "gap_x", "gap_y")], ["top_left", "132", "352"])

    def test_position_click_cancelled(self):
        with mock.patch.object(ck, "restart_one") as r, mock.patch.object(ck, "pick_point", lambda: ""):
            ck.apply_action(["pos", self.cfg, "click"])
        self.assertEqual(ck.conf_get(self.cfg, "alignment"), "top_right")
        r.assert_not_called()

    def test_position_clears_the_bar(self):
        xr = " 0: +HDMI-A-2 2560/600x1440/340+0+0  HDMI-A-2\n 1: +DP-1 1920/530x1080/300+2560+180  DP-1\n"
        bar = {"edge": "top", "output": "HDMI-A-2", "thickness": "44", "margin": "4", "floating": "true"}
        up = mock.Mock(returncode=0)
        with mock.patch.object(ck.subprocess, "run", lambda *a, **k: up), mock.patch.object(ck, "run", lambda *a: xr), \
                mock.patch.object(ck.mbwl_conf, "get", lambda s, k, d: bar.get(k, d)):
            ck.set_position(self.cfg, "top_right")
            self.assertEqual(ck.conf_get(self.cfg, "gap_y"), "78")
            ck.set_position(self.cfg, "bottom_right")
            self.assertEqual(ck.conf_get(self.cfg, "gap_y"), "60")
            bar["output"] = "DP-1"
            ck.set_position(self.cfg, "top_right")
            self.assertEqual(ck.conf_get(self.cfg, "gap_y"), "60")

    def test_next_to_another_conky(self):
        other = os.path.join(os.path.dirname(self.cfg), "other.conkyrc")
        with open(other, "w") as f:
            f.write("conky.config = {\n\talignment = 'top_left',\n};\n")
        wins = {self.cfg: {"X": 18, "Y": 500, "WIDTH": 240, "HEIGHT": 400}, other: {"X": 300, "Y": 90, "WIDTH": 200, "HEIGHT": 100}}
        xr = " 0: +HDMI-A-2 2560/600x1440/340+0+0  HDMI-A-2\n"
        with mock.patch.object(ck, "window_of", lambda p: wins.get(p, {})), mock.patch.object(ck, "run", lambda *a: xr):
            self.assertTrue(ck.place_next_to(self.cfg, other, "right"))
            self.assertEqual([ck.conf_get(self.cfg, k) for k in ("alignment", "gap_x", "gap_y")], ["top_left", "522", "102"])
            self.assertTrue(ck.place_next_to(self.cfg, other, "left"))
            self.assertEqual([ck.conf_get(self.cfg, k) for k in ("gap_x", "gap_y")], ["62", "102"])
            ck.conf_set(other, "alignment", "bottom_left", quote=True)
            self.assertTrue(ck.place_next_to(self.cfg, other, "right"))
            self.assertEqual([ck.conf_get(self.cfg, k) for k in ("alignment", "gap_y")], ["bottom_left", str(1440 - 190 + 12)])
            self.assertFalse(ck.place_next_to(self.cfg, "gone", "right"))

    def test_above_and_below_another_conky(self):
        other = os.path.join(os.path.dirname(self.cfg), "other2.conkyrc")
        with open(other, "w") as f:
            f.write("conky.config = {\n\talignment = 'top_right',\n};\n")
        wins = {self.cfg: {"X": 18, "Y": 500, "WIDTH": 240, "HEIGHT": 100}, other: {"X": 300, "Y": 400, "WIDTH": 300, "HEIGHT": 200}}
        xr = " 0: +HDMI-A-2 2560/600x1440/340+0+0  HDMI-A-2\n"
        with mock.patch.object(ck, "window_of", lambda p: wins.get(p, {})), mock.patch.object(ck, "run", lambda *a: xr):
            self.assertTrue(ck.place_next_to(self.cfg, other, "below"))
            self.assertEqual([ck.conf_get(self.cfg, k) for k in ("alignment", "gap_x", "gap_y")], ["top_left", str(300 + 300 - 240 + 12), str(610 + 12)])
            self.assertTrue(ck.place_next_to(self.cfg, other, "above"))
            self.assertEqual(ck.conf_get(self.cfg, "gap_y"), str(400 - 100 - 10 + 12))
            wins[other]["Y"] = 50
            self.assertFalse(ck.place_next_to(self.cfg, other, "above"))

    def test_pin_puts_the_conky_on_the_output(self):
        xr = " 0: +DP-1 1920/1x1080/1+2560+180  DP-1\n 1: +HDMI-A-2 2560/1x1440/1+0+0  HDMI-A-2\n"
        conf = {("conky", "output"): "", ("bar", "output"): "HDMI-A-2"}
        with mock.patch.object(ck, "run", lambda *a: xr), mock.patch.object(ck.mbwl_conf, "get", lambda s, k, d: conf.get((s, k), d)):
            ck.pin_head(self.cfg)
            self.assertEqual(ck.conf_get(self.cfg, "xinerama_head"), "1")
            conf[("conky", "output")] = "DP-1"
            ck.pin_head(self.cfg)
            self.assertEqual(ck.conf_get(self.cfg, "xinerama_head"), "0")
            conf[("conky", "output")] = "gone"
            ck.pin_head(self.cfg)
            self.assertEqual(ck.conf_get(self.cfg, "xinerama_head"), "0")

    def test_pin_reads_quoted_session_lines(self):
        os.makedirs(ck.CONKY_DIR, exist_ok=True)
        rc = os.path.join(ck.CONKY_DIR, "quoted_mbcolor.conkyrc")
        session = os.path.join(ck.CONKY_DIR, "conky-sessionfile")
        for f in (rc, session):
            self.addCleanup(os.remove, f)
        open(rc, "w").close()
        with open(session, "w") as f:
            f.write('conky -q -c "%s" & sleep .5\n' % rc)
        seen = []
        with mock.patch.object(ck, "pin_head", seen.append):
            ck.pin_session()
        self.assertEqual(seen, [rc])

    def kind_cfg(self, text):
        path = os.path.join(tempfile.mkdtemp(), "kind.conkyrc")
        with open(path, "w") as f:
            f.write(text)
        return path

    def test_kinds(self):
        self.assertEqual(ck.kind_of(self.kind_cfg(CLOCK)), "clock")
        self.assertEqual(ck.kind_of(self.kind_cfg(NETWORK)), "network")
        self.assertEqual(ck.kind_of(self.kind_cfg("conky.text = [[\n${image ${template0} -s ${template1}}\n]];\n")), "logo")
        self.assertEqual(ck.kind_of(self.kind_cfg("conky.text = [[\n${image a.png -p 1,2 -s 64x64}\n]];\n")), "")
        self.assertEqual(ck.kind_of(self.cfg), "")

    def test_templates(self):
        path = self.kind_cfg(CLOCK)
        self.assertEqual(ck.tpl_get(path, 1), "%A %B %d")
        with mock.patch.object(ck, "restart_one"):
            ck.apply_action(["tpl", path, "0", "%I:%M %p"])
            ck.apply_action(["clock-size", path, "96"])
        self.assertEqual((ck.tpl_get(path, 0), ck.tpl_get(path, 4), ck.tpl_get(path, 5), ck.tpl_get(path, 2)), ("%I:%M %p", "96", "48", "Noto Sans"))
        self.assertIn("${time ${template0}}", open(path).read())

    def test_seconds_and_date_flags(self):
        os.makedirs(os.path.dirname(ck.flag_file("seconds")), exist_ok=True)
        self.addCleanup(lambda: [os.remove(ck.flag_file(n)) for n in ("seconds", "date") if os.path.exists(ck.flag_file(n))])
        for name in ("seconds", "date"):
            self.assertFalse(os.path.exists(ck.flag_file(name)))
            with mock.patch.object(ck, "restart_one") as r:
                ck.apply_action(["toggle-file", self.cfg, name])
            self.assertTrue(os.path.exists(ck.flag_file(name)))
            r.assert_not_called()
            ck.toggle_flag(name)
            self.assertFalse(os.path.exists(ck.flag_file(name)))

    def test_logo_size_changes_the_window(self):
        path = self.kind_cfg("conky.config = {\n    template0 = [[a.png]],\n    template1 = [[96x96]],\n    minimum_width = 96,\n};\nconky.text = [[\n${image ${template0} -s ${template1}}\n]];\n")
        with mock.patch.object(ck, "restart_one"):
            ck.apply_action(["logo-size", path, "192"])
        self.assertEqual((ck.tpl_get(path, 1), ck.conf_get(path, "minimum_width"), ck.conf_get(path, "minimum_height")), ("192x192", "192", "192"))

    def test_logo_colors_menu_and_action(self):
        path = self.kind_cfg("conky.text = [[\n${image ${template0} -s ${template1}}\n]];\n")
        with mock.patch.object(ck, "colors_module") as cm:
            cm.return_value.logo_settings.return_value = ("follow", "#112233", True)
            out = ck.menu_csv(path, "logo")
        self.assertIn(ck.radio(True) + "Foreground: default,", out)
        self.assertIn(ck.radio(True) + "Background: pick a color...,", out)
        self.assertIn("Reverse,", out)
        with mock.patch.object(ck.mbwl_logo, "style", return_value="solar"):
            out = ck.menu_csv(path, "logo")
        self.assertIn(f"{ck.radio(True)}Solar,mbwl-conky logo-style {path} solar,", out)
        self.assertIn(f"Add SVG...,mbwl-conky logo-style {path} add,list-add", out)
        with mock.patch.object(ck.subprocess, "run") as run, mock.patch.object(ck.mbwl_logo, "pick", side_effect=["", "/a.svg"]):
            ck.apply_action(["logo-style", path, "solar"])
            ck.apply_action(["logo-style", path, "add"])  # cancelled
            ck.apply_action(["logo-style", path, "add"])
        self.assertEqual([c.args[0] for c in run.call_args_list], [["mbwl-logo", "set", "solar"], ["mbwl-logo", "add", "/a.svg"]])
        with mock.patch.object(ck.subprocess, "run") as run:
            ck.apply_action(["logo-colors", path, "bg", "pick"])
        self.assertEqual(run.call_args.args[0], ["mbwl-colors", "logo", "bg", "pick"])

    def test_missing_template_does_not_restart(self):
        path = self.kind_cfg("conky.config = {\n    template0 = [[%H]],\n};\nconky.text = [[\n${time ${template0}}\n]];\n")
        with mock.patch.object(ck, "restart_one") as r:
            ck.apply_action(["clock-size", path, "96"])
        r.assert_not_called()

    def test_network_device(self):
        path = self.kind_cfg(NETWORK)
        self.assertEqual(ck.net_device(path), "enp0s3")
        ck.set_net_device(path, "wlo1")
        text = open(path).read()
        self.assertEqual(text.count("wlo1"), 4)
        self.assertIn("enp0s3x", text)
        self.assertEqual(ck.net_device(path), "wlo1")

    def test_kind_menus_parse(self):
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib", "mbwl-menu"))
        from mbwl_menu.csvparse import ROOT, parse
        with mock.patch.object(ck, "net_devices", lambda: ["enp4s0", "wlo1"]):
            for text, views in ((CLOCK, ("clock", "clock-time", "clock-date", "clock-size")), (NETWORK, ("network",)),
                                ("conky.text = [[\n${image ${template0} -s ${template1}}\n]];\n", ("logo",))):
                path = self.kind_cfg(text)
                for view in views:
                    warnings = []
                    items = parse(ck.menu_csv(path, view), warn=warnings.append)[ROOT]
                    self.assertTrue(items, view)
                    self.assertEqual(warnings, [], view)
                    for it in items:
                        self.assertNotIn("^", it.cmd, view)
                        self.assertTrue(it.kind == "sep" or it.pipe or it.cmd.startswith("mbwl-conky"), (view, it))
        root = parse(ck.menu_csv(self.kind_cfg(CLOCK)), warn=lambda w: None)[ROOT]
        self.assertIn("Clock", [i.desc for i in root])

    def test_follow_is_kept_per_conky(self):
        saved = {}
        with mock.patch.object(ck.mbwl_conf, "section", lambda n: dict(saved.get(n, {}))), \
                mock.patch.object(ck.mbwl_conf, "save", lambda n, v: saved.update({n: v})):
            self.assertEqual(ck.follow_of(self.cfg), "")
            ck.set_follow(self.cfg, "light")
            self.assertEqual(ck.follow_of(self.cfg), "light")
            ck.set_follow(self.cfg, "")
            self.assertEqual(ck.follow_of(self.cfg), "")
            self.assertEqual(saved["conky_colors"], {})

    def test_recolor_only_touches_the_conkies_that_follow(self):
        os.makedirs(ck.CONKY_DIR, exist_ok=True)
        follows = os.path.join(ck.CONKY_DIR, "follows.conkyrc")
        own = os.path.join(ck.CONKY_DIR, "own.conkyrc")
        for f in (follows, own):
            self.addCleanup(os.remove, f)
            with open(f, "w") as fh:
                fh.write(SAMPLE)
        scheme = {"default_color": "#111111", "color1": "#222222", "own_window_colour": "#333333"}
        modes = {"follows": "dark"}
        with mock.patch.object(ck, "wall_scheme", lambda light: scheme), \
                mock.patch.object(ck.mbwl_conf, "section", lambda n: dict(modes)):
            ck.recolor_all()
        self.assertEqual([ck.conf_get(follows, k) for k in ("default_color", "color1", "own_window_colour")], ["#111111", "#222222", "#333333"])
        self.assertEqual(ck.conf_get(own, "default_color"), "#f8f8ff")

    def test_follow_action_applies_and_a_choice_stops_following(self):
        saved = {}
        scheme = {"default_color": "#111111", "color1": "#222222"}
        with mock.patch.object(ck.mbwl_conf, "section", lambda n: dict(saved.get(n, {}))), mock.patch.object(ck.mbwl_conf, "save", lambda n, v: saved.update({n: v})), \
                mock.patch.object(ck, "wall_scheme", lambda light: scheme), mock.patch.object(ck, "restart_one"):
            ck.apply_action(["follow", self.cfg, "dark"])
            self.assertEqual(saved["conky_colors"][ck.follow_key(self.cfg)], "dark")
            self.assertEqual(ck.conf_get(self.cfg, "color1"), "#222222")
            with mock.patch.object(ck, "desktop_scheme", lambda: scheme):
                ck.apply_action(["scheme", self.cfg, "desktop"])
            self.assertEqual(saved["conky_colors"], {})
            ck.apply_action(["follow", self.cfg, "dark"])
            with mock.patch.object(ck, "pick_point", lambda: ""), mock.patch.object(ck.subprocess, "run", lambda *a, **k: mock.Mock(stdout="#abcdef\n")):
                ck.pick_color(self.cfg, "color1")
            self.assertEqual(saved["conky_colors"], {})
            self.assertEqual(ck.conf_get(self.cfg, "color1"), "#abcdef")

    def test_light_scheme_swaps_background_and_text(self):
        colors = ["#101018", "#f0f0e8", "#cc3333", "#33aa55", "#3355cc"]
        dark, light = ck.scheme_from(colors, True), ck.scheme_from(colors, True, light=True)
        self.assertEqual((light["own_window_colour"], light["color0"]), (dark["color0"], dark["own_window_colour"]))
        mod = ck.colors_module()
        self.assertGreater(mod.hsl(light["own_window_colour"])[2], 0.5)
        self.assertLessEqual(mod.hsl(light["color1"])[2], 0.41)

    def test_saved_scheme_keeps_borders_and_shadow(self):
        with mock.patch.object(ck, "SCHEME_DIR", os.path.join(tempfile.mkdtemp(), "schemes")):
            ck.save_scheme("full", ck.current_scheme(self.cfg))
            loaded = ck.load_scheme("full")
        self.assertEqual((loaded["draw_borders"], loaded["border_width"]), ("true", "2"))
        ck.conf_set(self.cfg, "border_width", "6")
        ck.apply_scheme(self.cfg, loaded)
        self.assertEqual(ck.conf_get(self.cfg, "border_width"), "2")

    def test_default_color_is_the_text_when_the_conky_has_no_border_color(self):
        scheme = {"default_color": "#111111", "color0": "#eeeeee", "color1": "#222222"}
        plain = os.path.join(tempfile.mkdtemp(), "logo.conkyrc")
        with open(plain, "w") as fh:
            fh.write("conky.config = {\n    default_color = '#ffffff',\n}\n")
        ck.apply_scheme(plain, scheme)
        self.assertEqual(ck.conf_get(plain, "default_color"), "#eeeeee")

    def test_session_line_quotes_a_path_with_spaces(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        calls = []
        with mock.patch.object(ck, "SESSION", os.path.join(d, "session")), mock.patch.object(ck, "pin_head"), popen(calls):
            ck.start_one("/x/a b/c.conkyrc")
            ck.start_one(os.path.expanduser("~/.config/conky/d.conkyrc"))
            lines = open(os.path.join(d, "session")).read().splitlines()
        self.assertEqual(lines[0], "conky -c '/x/a b/c.conkyrc' & sleep .5")
        self.assertEqual(lines[1], "conky -c ~/.config/conky/d.conkyrc & sleep .5")
        self.assertEqual(calls, [["conky", "-c", "/x/a b/c.conkyrc"], ["conky", "-c", os.path.expanduser("~/.config/conky/d.conkyrc")]])

    def test_border_width_sets_the_margins(self):
        ck.set_border_width(self.cfg, 6)
        self.assertEqual([ck.conf_get(self.cfg, k) for k in ("border_width", "border_outer_margin", "border_inner_margin")], ["6", "3", "7"])
        ck.set_border_width(self.cfg, 1)
        self.assertEqual([ck.conf_get(self.cfg, k) for k in ("border_outer_margin", "border_inner_margin")], ["7", "8"])

    def test_shades(self):
        ck.set_shades(self.cfg, "outline")
        self.assertEqual((ck.conf_get(self.cfg, "draw_shades"), ck.conf_get(self.cfg, "draw_outline")), ("false", "true"))
        ck.set_shades(self.cfg, "no")
        self.assertEqual((ck.conf_get(self.cfg, "draw_shades"), ck.conf_get(self.cfg, "draw_outline")), ("false", "false"))

    def test_font_size_and_family(self):
        self.assertEqual(ck.font_of(self.cfg), ("Droid Sans", 11))
        ck.set_font(self.cfg, size=9)
        self.assertEqual(ck.conf_get(self.cfg, "font"), "Droid Sans:size=9")
        ck.set_font(self.cfg, family="Ubuntu Mono", size=12)
        self.assertEqual(ck.conf_get(self.cfg, "font"), "Ubuntu Mono:size=12")

    def test_scheme_sets_only_keys_the_conky_has(self):
        ck.apply_scheme(self.cfg, {"default_color": "#111111", "color1": "#222222", "color2": "#333333", "own_window_colour": "#444444"})
        self.assertEqual([ck.conf_get(self.cfg, k) for k in ("default_color", "color1", "color2", "own_window_colour")],
                         ["#111111", "#222222", "", "#444444"])

    def test_scheme_from_colors(self):
        s = ck.scheme_from(["#101010", "#f0f0f0", "#cc3333", "#33cc33", "#3333cc"], False)
        self.assertEqual((s["own_window_colour"], s["color0"]), ("#101010", "#f0f0f0"))
        self.assertEqual({s["color1"], s["color2"], s["color3"]}, {"#cc3333", "#33cc33", "#3333cc"})

    def test_saved_schemes(self):
        with mock.patch.object(ck, "SCHEME_DIR", os.path.join(tempfile.mkdtemp(), "schemes")):
            ck.save_scheme("my/scheme", ck.current_scheme(self.cfg))
            self.assertEqual(ck.saved_schemes(), ["myscheme"])
            self.assertEqual(ck.load_scheme("myscheme")["color1"], "#309552")
            ck.save_scheme("  ", {})
            self.assertEqual(ck.saved_schemes(), ["myscheme"])

    def test_font_size_keeps_other_attributes(self):
        ck.conf_set(self.cfg, "font", "Ubuntu:bold", quote=True)
        ck.set_font(self.cfg, size=11)
        self.assertEqual(ck.conf_get(self.cfg, "font"), "Ubuntu:bold:size=11")

    def test_get_ignores_a_trailing_comment(self):
        ck.conf_set(self.cfg, "draw_borders", "true, -- show")
        self.assertEqual(ck.conf_get(self.cfg, "draw_borders"), "true")

    def test_position_click_uses_the_monitor_origin(self):
        with mock.patch.object(ck, "restart_one"), mock.patch.object(ck, "pick_point", lambda: "2700 100\n"), \
                mock.patch.object(ck, "run", lambda *a: " 0: +A 1920/1x1080/1+0+0  A\n 1: +B 1920/1x1080/1+2560+0  B\n"):
            ck.conf_set(self.cfg, "xinerama_head", "1")
            ck.apply_action(["pos", self.cfg, "click"])
        self.assertEqual([ck.conf_get(self.cfg, k) for k in ("gap_x", "gap_y")], ["152", "112"])

    def test_stop_removes_only_its_session_line(self):
        session = os.path.join(ck.CONKY_DIR, "conky-sessionfile")
        with open(session, "w") as f:
            f.write("conky -c ~/.config/conky/demo_mbcolor.conkyrc & sleep .5\nconky -c ~/.config/conky/mydemo_mbcolor.conkyrc & sleep .5\n")
        self.addCleanup(os.remove, session)
        with mock.patch.object(ck.subprocess, "run"):
            ck.stop_one(os.path.join(ck.CONKY_DIR, "demo_mbcolor.conkyrc"))
        self.assertEqual(open(session).read(), "conky -c ~/.config/conky/mydemo_mbcolor.conkyrc & sleep .5\n")

    def test_menus_parse(self):
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib", "mbwl-menu"))
        from mbwl_menu.csvparse import ROOT, parse
        for view in ("", "position", "align", "next", "borders", "font", "colors", "schemes"):
            warnings = []
            items = parse(ck.menu_csv(self.cfg, view), warn=warnings.append)[ROOT]
            self.assertTrue(items, view)
            self.assertEqual(warnings, [], view)
        root = ck.menu_csv(self.cfg)
        pos = [i for i in parse(root, warn=lambda w: None)[ROOT] if i.desc == "Position"][0]
        self.assertTrue(pos.pipe.endswith("position"), pos)
        self.assertIn("^pipe(mbwl-conky menu", root)
        self.assertIn("\u2610  Transparent", root)


class SpreadTest(unittest.TestCase):
    def test_spread_keeps_the_first_accent_and_gives_three_tones(self):
        mod = ck.colors_module()
        for accents in (["#aa0000"], ["#aa0000", "#00aa00"], ["#aa0000", "#aa0000", "#aa0000"], ["#808080"], ["#000000"], ["#ffffff"]):
            got = ck.spread(mod, accents)
            self.assertEqual(got[0], accents[0])
            self.assertEqual(len(set(got)), 3, accents)

    def test_spread_leaves_distinct_accents_alone(self):
        self.assertEqual(ck.spread(ck.colors_module(), ["#aa0000", "#00aa00", "#0000aa"]), ["#aa0000", "#00aa00", "#0000aa"])


class ConkyProfileTest(unittest.TestCase):
    def setUp(self):
        patch = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": os.path.join(tmp, "config")})
        patch.start()
        self.addCleanup(patch.stop)

    def test_desktop_colors_come_from_the_conky_profile(self):
        ck.mbwl_profile.save("cprof", {"bg": "#010203", "bg_alt": "#020304", "fg": "#fafbfc", "accent": "#aa0000", "accent_fg": "#000000", "border": "#050607"})
        self.addCleanup(ck.mbwl_profile.delete, "cprof")
        ck.mbwl_profile.use("conky", "cprof")
        scheme = ck.desktop_scheme()
        self.assertEqual((scheme["own_window_colour"], scheme["color0"], scheme["default_color"]), ("#010203", "#fafbfc", "#050607"))
        self.assertEqual(ck.desktop_colors()[-1], "#aa0000")
        self.assertEqual(len({scheme["color1"], scheme["color2"], scheme["color3"]}), 3)


class FollowLogoTest(unittest.TestCase):
    def test_sysinfo_takes_the_logo_image_and_gives_it_back(self):
        os.makedirs(ck.CONKY_DIR, exist_ok=True)
        logo, info = (os.path.join(ck.CONKY_DIR, n + ".conkyrc") for n in ("logo", "info"))
        open(logo, "w").write("template0 = [[/pics/own.svg]],\n${image ${template0} -s ${template1}}\n")
        open(info, "w").write("template0 = [[/link.svg]],\n${image ${template0} -p 151,50 -s 64x64}\n")
        self.addCleanup(os.remove, logo)
        self.addCleanup(os.remove, info)
        saved = {}
        with mock.patch.object(ck.mbwl_conf, "section", lambda name: dict(saved)), \
             mock.patch.object(ck.mbwl_conf, "save", lambda name, values: (saved.clear(), saved.update(values))), \
             mock.patch.object(ck, "running_configs", lambda: []), \
             mock.patch.object(ck, "restart_one", lambda path: None):
            ck.main(["logo-follow", info, "on"])
            self.assertEqual(ck.tpl_get(info, 0), "/pics/own.svg")
            ck.main(["logo-follow", info, "off"])
            self.assertEqual(ck.tpl_get(info, 0), ck.mbwl_logo.conky_link())


if __name__ == "__main__":
    unittest.main()
