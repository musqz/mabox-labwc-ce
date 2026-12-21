import importlib.machinery
import importlib.util
import json
import os
import socket
import struct
import sys
import tempfile
import threading
import unittest

SCRIPTS = os.path.join(os.path.dirname(__file__), "..", "lib", "scripts")
sys.path.insert(0, SCRIPTS)
import mbwl_greetd  # noqa: E402


def load(name):
    path = os.path.join(SCRIPTS, name)
    spec = importlib.util.spec_from_loader(name, importlib.machinery.SourceFileLoader(name, path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


gr = load("mbwl-greeter")


class Check(unittest.TestCase):
    def test_accepts_choices_and_ranges(self):
        self.assertEqual(gr.check("fill", "fit"), "fit")
        self.assertEqual(gr.check("width", "400"), "400")
        self.assertEqual(gr.check("monitor", "HDMI-A-1"), "HDMI-A-1")

    def test_rejects_bad_values(self):
        for key, val in (("fill", "tile"), ("width", "10"), ("font_size", "x"), ("monitor", "a b"), ("color", "red"), ("wallpaper", "/nope.png")):
            with self.assertRaises(ValueError, msg=f"{key}={val}"):
                gr.check(key, val)

    def test_conf_text_has_colors_and_settings(self):
        with tempfile.TemporaryDirectory() as home:
            os.makedirs(os.path.join(home, "mabox-labwc-ce"))
            with open(os.path.join(home, "mabox-labwc-ce", "colors.conf"), "w") as fh:
                fh.write("bg=#101010\nfg=nonsense\naccent=#5581e8\n")
            old = os.environ.get("XDG_CONFIG_HOME")
            os.environ["XDG_CONFIG_HOME"] = home
            try:
                text = gr.conf_text(home)
            finally:
                os.environ.pop("XDG_CONFIG_HOME") if old is None else os.environ.update(XDG_CONFIG_HOME=old)
        lines = text.splitlines()
        self.assertIn("bg=#101010", lines)
        self.assertIn("accent=#5581e8", lines)
        self.assertNotIn("fg=nonsense", lines)
        self.assertIn("fill=crop", lines)


class Protocol(unittest.TestCase):
    def serve(self, server, replies, seen):
        def run():
            for reply in replies:
                seen.append(mbwl_greetd.recv(server))
                mbwl_greetd.send(server, reply)
        t = threading.Thread(target=run)
        t.start()
        return t

    def client(self):
        a, b = socket.socketpair()
        g = mbwl_greetd.Greetd.__new__(mbwl_greetd.Greetd)
        g.sock = a
        return g, b

    def test_frame_is_native_length_then_json(self):
        a, b = socket.socketpair()
        mbwl_greetd.send(a, {"type": "cancel_session"})
        (size,) = struct.unpack("=I", b.recv(4))
        self.assertEqual(json.loads(b.recv(size)), {"type": "cancel_session"})

    def test_login_ok(self):
        g, server = self.client()
        seen = []
        t = self.serve(server, [{"type": "auth_message", "auth_message_type": "secret", "auth_message": "Password:"},
                                {"type": "success"}, {"type": "success"}], seen)
        self.assertEqual(g.login("vogel", "pw", ["labwc"]), (True, ""))
        t.join()
        self.assertEqual(seen[1], {"type": "post_auth_message_response", "response": "pw"})
        self.assertEqual(seen[2]["cmd"], ["labwc"])

    def test_wrong_password_cancels(self):
        g, server = self.client()
        seen = []
        t = self.serve(server, [{"type": "auth_message", "auth_message_type": "secret", "auth_message": "Password:"},
                                {"type": "error", "error_type": "auth_error", "description": "Authentication failed"},
                                {"type": "success"}], seen)
        self.assertEqual(g.login("vogel", "bad", ["labwc"]), (False, "Authentication failed"))
        t.join()
        self.assertEqual(seen[-1], {"type": "cancel_session"})

    def test_failed_start_cancels_the_session(self):
        g, server = self.client()
        seen = []
        t = self.serve(server, [{"type": "auth_message", "auth_message_type": "secret", "auth_message": "Password:"},
                                {"type": "success"},
                                {"type": "error", "error_type": "error", "description": "no such command"},
                                {"type": "success"}], seen)
        self.assertEqual(g.login("vogel", "pw", ["nope"]), (False, "no such command"))
        t.join()
        self.assertEqual(seen[-1], {"type": "cancel_session"})


class Profiles(unittest.TestCase):
    def test_use_replaces_the_look_and_keeps_the_wallpaper(self):
        cur = {"wallpaper": "/a.png", "monitor": "DP-1", "fill": "fit", "style": "tui", "font": "Monospace", "bg": "#000000", "width": "400"}
        out = gr.with_profile(cur, {"style": "line", "width": "300"})
        self.assertEqual(out, {"wallpaper": "/a.png", "monitor": "DP-1", "fill": "fit", "style": "line", "width": "300"})

    def test_profile_colors_beat_the_desktop(self):
        cfg = {**gr.DEFAULTS, "bg": "#000000"}
        with tempfile.TemporaryDirectory() as home:
            old = os.environ.get("XDG_CONFIG_HOME")
            os.environ["XDG_CONFIG_HOME"] = home
            try:
                lines = gr.conf_text(home, cfg).splitlines()
            finally:
                os.environ.pop("XDG_CONFIG_HOME") if old is None else os.environ.update(XDG_CONFIG_HOME=old)
        self.assertEqual(lines.count("bg=#000000"), 1)
        self.assertNotIn("profile=", "\n".join(lines))

    def test_style_font_and_color_keys(self):
        self.assertEqual(gr.check("style", "tui"), "tui")
        self.assertEqual(gr.check("font", "DejaVu Sans Mono"), "DejaVu Sans Mono")
        self.assertEqual(gr.check("accent", "#33ff66"), "#33ff66")
        for key, val in (("style", "fancy"), ("font", "a;b"), ("accent", "green")):
            with self.assertRaises(ValueError):
                gr.check(key, val)

    def test_shipped_profiles_are_valid(self):
        folder = os.path.join(SCRIPTS, "..", "..", "lists", "greeter-profiles")
        names = [f for f in os.listdir(folder) if f.endswith(".conf")]
        self.assertGreaterEqual(len(names), 5)
        for f in names:
            for line in open(os.path.join(folder, f)):
                k, _, v = line.strip().partition("=")
                self.assertIn(k, gr.ALLOWED, f)
                gr.check(k, v)


class Keyboard(unittest.TestCase):
    def test_layout_comes_from_the_environment_file_and_variables(self):
        from unittest import mock
        with tempfile.TemporaryDirectory() as home:
            os.makedirs(os.path.join(home, "mabox-labwc-ce"))
            open(os.path.join(home, "mabox-labwc-ce", "environment"), "w").write('# XKB_DEFAULT_LAYOUT=se\nexport XKB_DEFAULT_LAYOUT="de"\nXKB_DEFAULT_OPTIONS=grp:alt_shift_toggle\n')
            env = {k: v for k, v in os.environ.items() if not k.startswith("XKB_")}
            with mock.patch.dict(os.environ, {**env, "XDG_CONFIG_HOME": home}, clear=True):
                self.assertEqual(gr.xkb_lines(), "xkb_layout=de\nxkb_options=grp:alt_shift_toggle\n")
                os.environ["XKB_DEFAULT_VARIANT"] = "nodeadkeys"
                self.assertIn("xkb_variant=nodeadkeys\n", gr.xkb_lines())


class ApplyRoot(unittest.TestCase):
    def run_apply(self, target, stdin_text):
        import io
        import pwd
        import subprocess
        from unittest import mock
        real = subprocess.run

        def run(cmd, **kw):  # dropping the uid needs root
            for k in ("user", "group", "extra_groups"):
                kw.pop(k, None)
            return real(cmd, **kw)

        me = pwd.getpwuid(os.getuid())
        with mock.patch.object(gr, "TARGET", target), mock.patch("os.chown"), mock.patch("os.fchown"), \
                mock.patch.dict(os.environ, {"PKEXEC_UID": str(me.pw_uid)}), mock.patch.object(gr.subprocess, "run", run), \
                mock.patch("pwd.getpwnam", return_value=me), mock.patch("grp.getgrnam", return_value=mock.Mock(gr_gid=me.pw_gid)), \
                mock.patch("sys.stdin", io.StringIO(stdin_text)):
            gr.apply_root()

    def test_writes_conf_and_wallpaper(self):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "a.png")
            open(src, "wb").write(b"img")
            target = os.path.join(d, "t")
            self.run_apply(target, f"style=tui\nwallpaper={src}\n")
            self.assertEqual(open(os.path.join(target, "wallpaper.png"), "rb").read(), b"img")
            self.assertEqual(open(os.path.join(target, "greeter.conf")).read(), f"style=tui\nwallpaper={target}/wallpaper.png\n")
            self.assertEqual(oct(os.stat(os.path.join(target, "greeter.conf")).st_mode & 0o777), "0o644")

    def test_planted_links_are_replaced_not_followed(self):
        with tempfile.TemporaryDirectory() as d:
            victim = os.path.join(d, "victim")
            open(victim, "w").write("keep")
            target = os.path.join(d, "t")
            os.makedirs(target)
            os.symlink(victim, os.path.join(target, "greeter.conf"))
            self.run_apply(target, "style=tui\n")
            self.assertEqual(open(victim).read(), "keep")
            self.assertFalse(os.path.islink(os.path.join(target, "greeter.conf")))
            self.assertEqual(open(os.path.join(target, "greeter.conf")).read(), "style=tui\n")

    def test_failed_apply_keeps_the_old_wallpaper_and_conf(self):
        with tempfile.TemporaryDirectory() as d:
            target = os.path.join(d, "t")
            os.makedirs(target)
            open(os.path.join(target, "wallpaper.png"), "w").write("old")
            open(os.path.join(target, "greeter.conf"), "w").write("style=tui\n")
            with self.assertRaises(SystemExit):
                self.run_apply(target, f"wallpaper={d}/missing.png\n")
            self.assertEqual(open(os.path.join(target, "wallpaper.png")).read(), "old")
            self.assertEqual(open(os.path.join(target, "greeter.conf")).read(), "style=tui\n")

    def test_old_wallpaper_of_another_type_is_removed(self):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "a.jpg")
            open(src, "wb").write(b"img")
            target = os.path.join(d, "t")
            os.makedirs(os.path.join(target, "wallpaper.x"))
            open(os.path.join(target, "wallpaper.png"), "w").write("old")
            self.run_apply(target, f"wallpaper={src}\n")
            self.assertEqual(sorted(os.listdir(target)), ["greeter.conf", "wallpaper.jpg", "wallpaper.x"])

    def test_keyboard_layout_is_kept(self):
        with tempfile.TemporaryDirectory() as d:
            target = os.path.join(d, "t")
            self.run_apply(target, "xkb_layout=de\nxkb_variant=nodeadkeys\n")
            self.assertEqual(open(os.path.join(target, "greeter.conf")).read(), "xkb_layout=de\nxkb_variant=nodeadkeys\n")
            with self.assertRaises(SystemExit):
                self.run_apply(target, "xkb_layout=de;rm\n")

    def test_rejects_unknown_keys(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(SystemExit):
                self.run_apply(os.path.join(d, "t"), "evil=1\n")


if __name__ == "__main__":
    unittest.main()
