import importlib.machinery
import importlib.util
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib", "mbwl-menu"))
from mbwl_menu.csvparse import parse  # noqa: E402

tmp = tempfile.mkdtemp()
os.environ["XDG_CONFIG_HOME"] = os.path.join(tmp, "config")
os.environ["XDG_CACHE_HOME"] = os.path.join(tmp, "cache")
path = os.path.join(os.path.dirname(__file__), "..", "lib", "scripts", "mbwl-wallpaper")
spec = importlib.util.spec_from_loader("mbwl_wallpaper", importlib.machinery.SourceFileLoader("mbwl_wallpaper", path))
wp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wp)


class WallpaperTest(unittest.TestCase):
    def setUp(self):
        for f in (wp.FAV, os.path.join(wp.CFG, "wallpaper-dirs"), wp.autotheme_file()):
            if os.path.exists(f):
                os.remove(f)

    def test_menus_start_with_the_header_row(self):
        for out in (wp.menu_csv(), wp.csv()):
            self.assertTrue(out.startswith(",,") and out.splitlines()[0].endswith("banner=1 header=1"), out[:80])
            self.assertNotIn("^sep(Wallpaper)", out)
        with mock.patch.object(wp.mbwl_header, "row", lambda name: ""):
            self.assertTrue(wp.csv().startswith("^sep(Wallpaper)"))

    def test_slideshow_settings(self):
        with mock.patch.object(wp.subprocess, "Popen") as popen:
            wp.main(["slideshow", "on"])
            self.assertIn("slideshow", popen.call_args[0][0])
            wp.main(["slideshow", "toggle"])
            self.assertFalse(wp.slideshow_on())
            self.assertEqual(popen.call_count, 1)
        wp.main(["slideshow", "interval", "90"])
        self.assertEqual((wp.interval(), wp.duration(90)), (90, "1 min 30 sec"))
        wp.main(["slideshow", "interval", "1"])
        self.assertEqual(wp.interval(), wp.MIN_INTERVAL)

    def test_slideshow_never_repeats_the_current_wallpaper(self):
        with mock.patch.object(wp, "images", lambda: ["/a.jpg", "/b.jpg"]), mock.patch.object(wp, "current", lambda: "/a.jpg"), \
                mock.patch.object(wp, "apply") as apply:
            for _ in range(10):
                wp.main(["slideshow", "next"])
            self.assertEqual({c.args[0] for c in apply.call_args_list}, {"/b.jpg"})

    def test_slideshow_needs_a_display(self):
        with mock.patch.dict(os.environ, {"WAYLAND_DISPLAY": ""}), mock.patch.object(wp.time, "sleep") as sleep:
            wp.slideshow_run()
            sleep.assert_not_called()

    def test_favorites_roundtrip(self):
        wp.fav_add("/a/one.jpg")
        wp.fav_add("/a/one.jpg")
        wp.fav_add("/a/two, x.jpg")
        self.assertEqual([p for _n, p in wp.favorites()], ["/a/one.jpg", "/a/two, x.jpg"])
        wp.fav_remove("/a/one.jpg")
        self.assertEqual([p for _n, p in wp.favorites()], ["/a/two, x.jpg"])

    def test_reads_hand_written_favorites(self):
        os.makedirs(os.path.dirname(wp.FAV), exist_ok=True)
        open(wp.FAV, "w").write("# Favorite wallpapers\n# LABEL(NAME),PATH\nBlue Lake,/x/lake.jpg\n")
        self.assertEqual(wp.favorites(), [("Blue Lake", "/x/lake.jpg")])

    def test_dirs(self):
        d = os.path.join(tmp, "walls")
        os.makedirs(d, exist_ok=True)
        wp.dir_add(d)
        wp.dir_add(d)
        self.assertEqual(wp.folders()[-1], d)
        self.assertEqual(wp.folders().count(d), 1)
        wp.write_dirs([])
        self.assertNotIn(d, wp.folders())

    def test_source_limits_random(self):
        a, b = (os.path.join(tmp, n) for n in ("src_a", "src_b"))
        for d, f in ((a, "a.jpg"), (b, "b.jpg")):
            os.makedirs(d, exist_ok=True)
            open(os.path.join(d, f), "w").close()
        wp.write_dirs([a, b])
        self.assertEqual(len(wp.images()), 2)
        wp.set_source(b)
        self.assertEqual([os.path.basename(p) for p in wp.images()], ["b.jpg"])
        wp.write_dirs([a])
        self.assertEqual(wp.source(), "")
        wp.write_dirs([a, b])
        wp.set_source("")
        self.assertEqual(len(wp.images()), 2)
        wp.write_dirs([])

    def test_source_edge_cases(self):
        full, empty = (os.path.join(tmp, n) for n in ("edge_full", "edge_empty"))
        os.makedirs(full, exist_ok=True)
        os.makedirs(empty, exist_ok=True)
        open(os.path.join(full, "a.jpg"), "w").close()
        open(os.path.join(wp.CFG, "wallpaper-dirs"), "w").write(f"  # old\n{full}/\n{empty}\n")
        self.assertEqual(wp.folders(), [full, empty])
        with self.assertRaises(SystemExit):
            wp.main(["dir", "use", empty])
        with self.assertRaises(SystemExit):
            wp.main(["dir", "use", os.path.join(tmp, "nope")])
        wp.set_source(empty)
        self.assertEqual([os.path.basename(p) for p in wp.images()], ["a.jpg"])
        wp.set_source(full)
        wp.main(["dir", "remove", full + "/"])
        self.assertEqual(wp.source(), "")
        wp.write_dirs([])

    def test_autotheme(self):
        self.assertTrue(wp.autotheme_on())
        wp.set_autotheme(False)
        self.assertFalse(wp.autotheme_on())
        wp.set_autotheme(True)
        self.assertTrue(wp.autotheme_on())

    def test_conf_and_bar_actions(self):
        self.assertEqual(wp.conf("bar_left", "random"), "random")
        os.makedirs(wp.CFG, exist_ok=True)
        open(os.path.join(wp.CFG, "mbwl.conf"), "w").write("[wallpaper]\nbar_left = favorite\npage_size = 5\n")
        self.assertEqual(wp.conf("bar_left", "random"), "favorite")
        self.assertEqual(wp.page_size(), 5)
        os.remove(os.path.join(wp.CFG, "mbwl.conf"))

    @unittest.skipUnless(shutil.which("magick"), "needs ImageMagick")
    def test_icon(self):
        os.makedirs(wp.CFG, exist_ok=True)
        img = os.path.join(tmp, "w.png")
        os.system(f"magick -size 300x100 xc:red {img}")
        open(os.path.join(wp.CFG, "colors.conf"), "w").write(f"wallpaper={img}\n")
        wp.make_icon()
        self.assertTrue(os.path.isfile(wp.ICON))

    def test_border_color(self):
        conf = os.path.join(wp.CFG, "mbwl.conf")
        os.makedirs(wp.CFG, exist_ok=True)
        for value, want in (("bluegrey", "#3d4654"), ("white", "white"), ("", "white"), ("-write /tmp/x", "white")):
            open(conf, "w").write(f"[bar]\nwallpaper_border = {value}\n")
            self.assertEqual(wp.border_color(), want)
        os.remove(conf)

    def test_fav_clear(self):
        img = os.path.join(tmp, "c.jpg")
        open(img, "w").close()
        wp.fav_add(img)
        wp.main(["fav", "clear"])
        self.assertEqual(wp.favorites(), [])

    def test_menu_csv_parses(self):
        d = os.path.join(tmp, "empty, walls")
        os.makedirs(d, exist_ok=True)
        wp.write_dirs([d])
        img = os.path.join(tmp, "#a, b.jpg")
        open(img, "w").close()
        wp.fav_add(img)
        menus = parse(wp.menu_csv())
        for tag in ("fav", "favlist", "favrm", "favclear", "dirs", "dirrm", "barbtn"):
            self.assertIn(tag, menus)
        self.assertIn("mbwl-bar set wallpaper_size=36", [i.cmd for i in menus["barbtn"]])
        self.assertIn("mbwl-colors style vibrant", [i.cmd for i in menus["colstyle"]])
        self.assertEqual([i.submenu for i in menus["fav"] if i.submenu], ["favlist", "favrm", "favclear"])
        self.assertIn("fav clear", menus["favclear"][0].cmd)
        # the thumbnail lists hold nothing but thumbnails, so they are as wide as the images
        for tag, action in (("favlist", " set "), ("favrm", "fav remove")):
            self.assertEqual(len(menus[tag]), 1)
            self.assertIn(action, menus[tag][0].cmd)
            self.assertIn(img, menus[tag][0].cmd)
        self.assertTrue(menus["dirs"][-1].cmd.endswith(f"dir use '{d}'"))


if __name__ == "__main__":
    unittest.main()
