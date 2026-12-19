import importlib.machinery
import importlib.util
import os
import shutil
import stat
import sys
import tempfile
import time
import unittest

root = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(root, "lib", "mbwl-menu"))
from mbwl_menu.csvparse import parse  # noqa: E402

path = os.path.join(root, "lib", "scripts", "mbwl-clip")
spec = importlib.util.spec_from_loader("mbwl_clip", importlib.machinery.SourceFileLoader("mbwl_clip", path))
clip = importlib.util.module_from_spec(spec)
spec.loader.exec_module(clip)

CLIPHIST = """#!/bin/sh
case "$1" in
list) printf '3\\tsecond, with comma\\n2\\t[[ binary data 12 KiB png 10x10 ]]\\n1\\t#hash\\n' ;;
decode) if [ "$2" = 2 ]; then magick -size 10x10 xc:red png:-; else printf 'decoded %s' "$2"; fi ;;
wipe) : > "$OUT.wiped" ;;
esac
"""
XDGOPEN = '#!/bin/sh\necho "$1" > "$OUT.opened"\n'
WLCOPY = '#!/bin/sh\ncat > "$OUT.copied"\n'


def tool(d, name, body):
    p = os.path.join(d, name)
    open(p, "w").write(body)
    os.chmod(p, os.stat(p).st_mode | stat.S_IXUSR)


class ClipTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.old = {k: os.environ.get(k) for k in ("PATH", "OUT", "XDG_RUNTIME_DIR")}
        tool(self.tmp, "cliphist", CLIPHIST)
        tool(self.tmp, "wl-copy", WLCOPY)
        tool(self.tmp, "xdg-open", XDGOPEN)
        self.cache, clip.CACHE = clip.CACHE, os.path.join(self.tmp, "cache")
        os.environ["XDG_RUNTIME_DIR"] = self.tmp
        os.environ["PATH"] = self.tmp + os.pathsep + os.environ["PATH"]
        os.environ["OUT"] = os.path.join(self.tmp, "out")

    def tearDown(self):
        clip.CACHE = self.cache
        for k, v in self.old.items():
            os.environ.pop(k, None) if v is None else os.environ.update({k: v})
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_menu_lists_entries(self):
        items = [i for i in parse(clip.csv())["root"] if i.kind == "item"]
        self.assertEqual([i.desc for i in items[:4]], ["second  with comma", "Image 12 KiB png 10x10", "Open image", "~#hash"])
        self.assertIn("pick 3", items[0].cmd)
        self.assertIn("pick 2", items[1].cmd)
        self.assertIn("open 2", items[2].cmd)
        self.assertEqual(items[-1].desc, "Clear history")

    @unittest.skipUnless(shutil.which("magick"), "needs ImageMagick")
    def test_image_has_a_thumbnail(self):
        items = [i for i in parse(clip.csv())["root"] if i.kind == "item"]
        self.assertTrue(os.path.isfile(items[1].icon), items[1].icon)
        self.assertIn("size=64", items[1].meta)
        clip.main(["wipe"])
        self.assertFalse(os.path.exists(clip.CACHE))

    def test_open_runs_the_default_viewer(self):
        clip.main(["open", "2"])
        for _ in range(50):
            if os.path.exists(os.environ["OUT"] + ".opened"):
                break
            time.sleep(0.05)
        self.assertTrue(open(os.environ["OUT"] + ".opened").read().strip().endswith("mbwl-clip/2.png"))

    def test_pick_copies_the_entry(self):
        clip.main(["pick", "3"])
        self.assertEqual(open(os.environ["OUT"] + ".copied").read(), "decoded 3")

    def test_pick_rejects_non_numbers(self):
        with self.assertRaises(SystemExit):
            clip.main(["pick", "3; rm"])

    def test_wipe(self):
        clip.main(["wipe"])
        self.assertTrue(os.path.exists(os.environ["OUT"] + ".wiped"))

    def test_without_cliphist(self):
        os.environ["PATH"] = "/nonexistent"
        self.assertIn("Install cliphist", clip.csv())


if __name__ == "__main__":
    unittest.main()
