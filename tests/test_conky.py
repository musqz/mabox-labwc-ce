import importlib.machinery
import importlib.util
import os
import stat
import tempfile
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


class ConkyTest(unittest.TestCase):
    def setUp(self):
        os.makedirs(MENUS, exist_ok=True)
        self.cfg = os.path.join(ck.CONKY_DIR, "demo_mbcolor.conkyrc")
        open(self.cfg, "w").close()

    def tearDown(self):
        for f in os.listdir(MENUS):
            os.remove(os.path.join(MENUS, f))
        os.remove(self.cfg)
        conf = os.path.join(os.environ["XDG_CONFIG_HOME"], "mabox-labwc-ce", "mbwl.conf")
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
        os.makedirs(os.path.join(os.environ["XDG_CONFIG_HOME"], "mabox-labwc-ce"), exist_ok=True)
        with open(os.path.join(os.environ["XDG_CONFIG_HOME"], "mabox-labwc-ce", "mbwl.conf"), "w") as f:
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
        self.assertEqual(calls, [["sh", session]])


if __name__ == "__main__":
    unittest.main()
