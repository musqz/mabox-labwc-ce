import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest

root = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(root, "lib", "mbwl-menu"))
from mbwl_menu.csvparse import ROOT, parse  # noqa: E402

SCRIPTS = os.path.join(root, "lib", "scripts")


class CaptureTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.shots = os.path.join(self.tmp, "shots")
        os.makedirs(self.shots)
        self.conf = os.path.join(self.tmp, "config", "musbox", "capture.conf")
        os.makedirs(os.path.dirname(self.conf))
        self.write_conf("shot_dir=%s\n" % self.shots)
        self.env = {**os.environ, "XDG_CONFIG_HOME": os.path.join(self.tmp, "config"), "XDG_RUNTIME_DIR": self.tmp,
                    "PATH": SCRIPTS + ":" + os.environ["PATH"]}
        # one output only, so the menus have no screen choice
        stub = os.path.join(self.tmp, "wlr-randr")
        with open(stub, "w") as f:
            f.write("#!/bin/sh\n")
        os.chmod(stub, os.stat(stub).st_mode | stat.S_IXUSR)
        self.env["PATH"] = self.tmp + ":" + self.env["PATH"]

    def write_conf(self, text):
        with open(self.conf, "w") as f:
            f.write(text)

    def cap(self, *argv):
        return subprocess.run([os.path.join(SCRIPTS, "mbwl-capture"), *argv], env=self.env, capture_output=True, text=True)

    def menu(self, *view):
        r = self.cap("menu", *view)
        self.assertEqual(r.returncode, 0, (view, r.stderr))
        return parse(r.stdout, warn=lambda m: self.fail(m))[ROOT]

    def test_menus_parse(self):
        for view in (["shot"], ["rec"], ["timer"], ["format"], ["fps"], ["audio"], ["container"], ["iv"], ["gifsize"], ["recent", "shot"], ["folder", "shot_dir"]):
            self.assertTrue(self.menu(*view) or view[0] == "recent", view)

    def test_interval_start_rows_run_the_interval_script(self):
        """A comma in a label would cut the command in half."""
        cmds = [i.cmd for i in self.menu("iv") if i.desc.startswith(("Start", "Click:"))]
        self.assertEqual([c.split()[:2] for c in cmds], [["mbwl-shots-interval", "-o"], ["mbwl-shots-interval", "-a"]])

    def test_menu_without_the_recording_folder(self):
        self.write_conf("rec_dir=%s\n" % os.path.join(self.tmp, "missing"))
        self.assertTrue(self.menu("rec"))

    def test_recent_is_five_newest_first(self):
        for n in range(7):
            p = os.path.join(self.shots, "s%d.png" % n)
            open(p, "w").close()
            os.utime(p, (1000 + n, 1000 + n))
        names = [i.desc for i in self.menu("recent", "shot")]
        self.assertEqual(names, ["s6.png", "s5.png", "s4.png", "s3.png", "s2.png"])

    def test_recent_quotes_and_skips(self):
        open(os.path.join(self.shots, "it's me.png"), "w").close()
        open(os.path.join(self.shots, "a,b.png"), "w").close()
        open(os.path.join(self.shots, "a~b.png"), "w").close()
        items = self.menu("recent", "shot")
        self.assertEqual([i.desc for i in items], ["it's me.png"])
        self.assertIn("xdg-open 'it'\\''s me.png'".split("'it")[0], items[0].cmd)
        self.assertIn("it'\\''s me.png", items[0].cmd)

    def test_set_keeps_other_keys(self):
        self.assertEqual(self.cap("set", "rec_fps", "60").returncode, 0)
        text = open(self.conf).read()
        self.assertIn("shot_dir=%s" % self.shots, text)
        self.assertIn("rec_fps=60\n", text)
        self.cap("set", "rec_fps", "15")
        self.assertEqual(open(self.conf).read().count("rec_fps="), 1)

    def test_set_rejects_bad_values(self):
        self.assertEqual(self.cap("set", "shot_format", "bmp").returncode, 2)
        self.assertEqual(self.cap("set", "nonsense", "1").returncode, 2)

    def test_choice_marks_current(self):
        self.cap("set", "shot_format", "jpg")
        marks = {i.desc for i in self.menu("format")}
        self.assertEqual(marks, {"○ png", "◉ jpg", "○ webp"})

    def test_status_idle(self):
        self.assertIn('"class":"idle"', self.cap("status").stdout)


if __name__ == "__main__":
    unittest.main()
