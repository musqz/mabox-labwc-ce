import importlib.machinery
import importlib.util
import os
import tempfile
import unittest
from unittest import mock

path = os.path.join(os.path.dirname(__file__), "..", "lib", "scripts", "mbwl-music")
spec = importlib.util.spec_from_loader("mbwl_music", importlib.machinery.SourceFileLoader("mbwl_music", path))
music = importlib.util.module_from_spec(spec)
spec.loader.exec_module(music)

STATIONS = "A,http://a\nB,-\nb1,http://b1\nb2,http://b2\nC,-\nc1,http://c1\n"


class StationsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(mock.patch.stopall)
        mock.patch.object(music, 'STATIONS', os.path.join(self.tmp.name, "stations.csv")).start()
        mock.patch.object(music, 'SEARCHES', os.path.join(self.tmp.name, "searches")).start()
        mock.patch.object(music, 'notify', lambda text: None).start()
        with open(music.STATIONS, "w") as f:
            f.write(STATIONS)
        music.write_m3u(os.path.join(music.SEARCHES, "1.m3u"), [("New, Radio", "http://new")])
        with open(os.path.join(music.SEARCHES, "1.query"), "w") as f:
            f.write("chill, out")

    def lines(self):
        with open(music.STATIONS) as f:
            return f.read().splitlines()

    def test_row_goes_to_the_end_of_its_group(self):
        music.add_station("1:0", "1")
        self.assertEqual(self.lines(), ["A,http://a", "B,-", "b1,http://b1", "b2,http://b2", "New Radio,http://new", "C,-", "c1,http://c1"])

    def test_leading_rows_form_the_first_group(self):
        music.add_station("1:0", "0")
        self.assertEqual(self.lines()[:2], ["A,http://a", "New Radio,http://new"])

    def test_new_group_is_named_after_the_search(self):
        music.add_station("1:0", "new")
        self.assertEqual(self.lines()[-2:], ["chill out,-", "New Radio,http://new"])
        music.write_m3u(os.path.join(music.SEARCHES, "1.m3u"), [("Other", "http://other")])
        music.add_station("1:0", "new")
        self.assertEqual(self.lines()[-2:], ["New Radio,http://new", "Other,http://other"])

    def test_known_url_is_not_added_twice(self):
        music.add_station("1:0", "1")
        before = self.lines()
        music.add_station("1:0", "2")
        self.assertEqual(self.lines(), before)

    def test_old_file_stays_as_bak(self):
        music.add_station("1:0", "1")
        with open(music.STATIONS + ".bak") as f:
            self.assertEqual(f.read(), STATIONS)

    def test_rows_stay_above_the_end_row(self):
        with open(music.STATIONS, "w") as f:
            f.write(STATIONS + "END,-\n")
        music.add_station("1:0", "2")
        self.assertEqual(self.lines()[-3:], ["c1,http://c1", "New Radio,http://new", "END,-"])
        music.write_m3u(os.path.join(music.SEARCHES, "1.m3u"), [("Other", "http://other")])
        music.add_station("1:0", "new")
        self.assertEqual(self.lines()[-3:], ["chill out,-", "Other,http://other", "END,-"])

    def test_new_group_in_missing_file(self):
        os.unlink(music.STATIONS)
        music.add_station("1:0", "new")
        self.assertEqual(self.lines(), ["chill out,-", "New Radio,http://new"])
        self.assertEqual(music.read_groups(music.STATIONS, True), [("chill out", [("New Radio", "http://new")])])



class PlaylistTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(mock.patch.stopall)
        mock.patch.object(music, 'PLAYLISTS', os.path.join(self.tmp.name, "playlists")).start()
        mock.patch.object(music, 'notify', lambda text: None).start()
        music.write_m3u(os.path.join(music.PLAYLISTS, "a.m3u"), [("one", "http://1"), ("two", "http://2")])
        music.write_m3u(os.path.join(music.PLAYLISTS, "b.m3u"), [("two", "http://2")])

    def items(self, name):
        return music.read_m3u(os.path.join(music.PLAYLISTS, name + ".m3u"))

    def test_remove(self):
        music.pl_remove("0", music.tag("http://1"))
        self.assertEqual(self.items("a"), [("two", "http://2")])

    def test_move_skips_a_track_the_target_has(self):
        music.pl_move("0", music.tag("http://2"), "1")
        self.assertEqual(self.items("a"), [("one", "http://1")])
        self.assertEqual(self.items("b"), [("two", "http://2")])
        music.pl_move("0", music.tag("http://1"), "1")
        self.assertEqual(self.items("b"), [("two", "http://2"), ("one", "http://1")])

    def test_a_stale_row_does_not_hit_another_track(self):
        music.pl_remove("0", music.tag("http://1"))
        with self.assertRaises(SystemExit):
            music.pl_remove("0", music.tag("http://1"))
        self.assertEqual(self.items("a"), [("two", "http://2")])

    def test_delete(self):
        music.pl_delete("0")
        self.assertEqual([os.path.basename(f) for f in music.playlist_files()], ["b.m3u"])

    def test_new_playlist_name_ignores_case(self):
        music.new_playlist("A")
        self.assertEqual(len(music.playlist_files()), 2)

    def test_new_playlist_name_is_cleaned(self):
        music.new_playlist("../My, list/")
        self.assertIn("My list.m3u", [os.path.basename(f) for f in music.playlist_files()])
        self.assertEqual(music.sane_name("   "), "")


class PlayOnTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(mock.patch.stopall)
        mock.patch.object(music, 'STATE', self.tmp.name).start()
        mock.patch.object(music, 'PLAYON', os.path.join(self.tmp.name, "play-off")).start()
        mock.patch.object(music, 'STEP', os.path.join(self.tmp.name, "step")).start()
        self.played = []
        mock.patch.object(music, 'start', lambda items, begin=0: self.played.append((items, begin))).start()

    def test_play_on_plays_the_list_from_the_track(self):
        music.play_from([1, 2, 3], 1)
        self.assertEqual(self.played, [([1, 2, 3], 1)])

    def test_play_on_off_plays_the_track_alone(self):
        music.toggle_play_on()
        music.play_from([1, 2, 3], 1)
        self.assertEqual(self.played, [([2], 0)])
        music.toggle_play_on()
        self.assertTrue(music.play_on())

    def test_jump_step(self):
        self.assertEqual(music.jump_step(), 30)
        music.set_step(60)
        self.assertEqual(music.jump_step(), 60)
        music.set_step(7)
        self.assertEqual(music.jump_step(), 30)


class StreamTest(unittest.TestCase):
    def serve(self, reply):
        import socket
        import threading
        srv = socket.socket()
        srv.bind(("127.0.0.1", 0))
        srv.listen(4)
        self.addCleanup(srv.close)

        def run():
            while True:
                try:
                    conn, _ = srv.accept()
                except OSError:
                    return
                conn.recv(4096)
                conn.sendall(reply)
                conn.close()
        threading.Thread(target=run, daemon=True).start()
        return "http://127.0.0.1:%d/s" % srv.getsockname()[1]

    def test_answers(self):
        self.assertTrue(music.stream_alive(self.serve(b"HTTP/1.0 200 OK\r\nContent-Type: audio/mpeg\r\n\r\nxxxx")))
        self.assertTrue(music.stream_alive(self.serve(b"ICY 200 OK\r\nicy-name: x\r\n\r\nxxxx")))

    def test_a_refusal_is_not_a_dead_stream(self):
        self.assertIsNone(music.stream_alive(self.serve(b"HTTP/1.0 403 Forbidden\r\n\r\n")))
        self.assertIsNone(music.stream_alive(self.serve(b"HTTP/1.0 503 Busy\r\n\r\n")))

    def test_other_schemes_are_not_judged(self):
        self.assertIsNone(music.stream_alive("mms://example.org/live"))

    def test_dead(self):
        self.assertFalse(music.stream_alive(self.serve(b"HTTP/1.0 404 Not Found\r\n\r\n")))
        self.assertFalse(music.stream_alive("http://127.0.0.1:1/none"))


class MenuTest(unittest.TestCase):
    def test_playlists_flyout_exists_without_playlists(self):
        import subprocess
        import sys
        with tempfile.TemporaryDirectory() as home:
            env = {**os.environ, "HOME": home, "XDG_STATE_HOME": home, "XDG_CACHE_HOME": home, "XDG_CONFIG_HOME": home, "XDG_RUNTIME_DIR": home}
            out = subprocess.run([sys.executable, path, "menu"], capture_output=True, text=True, env=env).stdout
        self.assertIn("^tag(pls)", out)
        self.assertIn("New playlist,", out)


class DeadTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(mock.patch.stopall)
        mock.patch.object(music, 'STATIONS', os.path.join(self.tmp.name, "stations.csv")).start()
        mock.patch.object(music, 'DEAD', os.path.join(self.tmp.name, "dead.json")).start()
        mock.patch.object(music, 'notify', lambda text: None).start()
        with open(music.STATIONS, "w") as f:
            f.write(STATIONS)

    def test_dead_rows_go_from_their_group_only(self):
        music.save_json(music.DEAD, ["http://b1", "http://c1"])
        music.remove_dead("1")
        self.assertEqual(music.read_groups(music.STATIONS, True), [
            ("Other", [("A", "http://a")]),
            ("B", [("b2", "http://b2")]), ("C", [("c1", "http://c1")])])
        with open(music.STATIONS + ".bak") as f:
            self.assertEqual(f.read(), STATIONS)
        self.assertEqual(music.load_json(music.DEAD, []), ["http://c1"])

    def test_clock(self):
        self.assertEqual((music.clock(75), music.clock(3725)), ("1:15", "1:02:05"))


class BarTest(unittest.TestCase):
    def out(self, fn, props, running=True):
        data = {"media-title": (True, props.get("title")), "pause": (True, props.get("pause", False)),
                "metadata": (True, props.get("meta")), "time-pos": (True, props.get("pos")), "duration": (True, props.get("len"))}
        with mock.patch.object(music, "running", lambda: running), \
                mock.patch.object(music, "mpv", lambda cmd, name: data[name]), \
                mock.patch("builtins.print") as pr:
            fn()
        return __import__("json").loads(pr.call_args[0][0])

    def test_artist_and_title(self):
        j = self.out(music.bar, {"title": "Song", "meta": {"artist": "Band"}})
        self.assertEqual((j["text"], j["class"]), ("Band – Song", "playing"))

    def test_artist_already_in_title(self):
        self.assertEqual(self.out(music.bar, {"title": "Band - Song", "meta": {"artist": "Band"}})["text"], "Band - Song")

    def test_paused_and_nothing_playing(self):
        self.assertEqual(self.out(music.bar, {"title": "Song", "pause": True})["class"], "paused")
        self.assertEqual(self.out(music.bar, {}, running=False)["text"], "")
        self.assertEqual(self.out(music.bar, {"title": ""})["text"], "")

    def test_time_of_a_track_and_a_stream(self):
        self.assertEqual(self.out(music.bar_time, {"pos": 62.4, "len": 185.0})["text"], "1:02 / 3:05")
        self.assertEqual(self.out(music.bar_time, {"pos": 5.0, "len": None})["text"], "")


if __name__ == "__main__":
    unittest.main()
