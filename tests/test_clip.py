import importlib.machinery
import importlib.util
import os
import shutil
import stat
import sys
import tempfile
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
decode) printf 'decoded %s' "$2" ;;
wipe) : > "$OUT.wiped" ;;
esac
"""
WLCOPY = '#!/bin/sh\ncat > "$OUT.copied"\n'


def tool(d, name, body):
    p = os.path.join(d, name)
    open(p, "w").write(body)
    os.chmod(p, os.stat(p).st_mode | stat.S_IXUSR)


class ClipTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.old = {k: os.environ.get(k) for k in ("PATH", "OUT")}
        tool(self.tmp, "cliphist", CLIPHIST)
        tool(self.tmp, "wl-copy", WLCOPY)
        os.environ["PATH"] = self.tmp + os.pathsep + os.environ["PATH"]
        os.environ["OUT"] = os.path.join(self.tmp, "out")

    def tearDown(self):
        for k, v in self.old.items():
            os.environ.pop(k, None) if v is None else os.environ.update({k: v})
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_menu_lists_entries(self):
        items = [i for i in parse(clip.csv())["root"] if i.kind == "item"]
        self.assertEqual([i.desc for i in items[:3]], ["second  with comma", "[[ binary data 12 KiB png 10x10 ]]", "~#hash"])
        self.assertIn("pick 3", items[0].cmd)
        self.assertEqual(items[1].icon, "image-x-generic")
        self.assertEqual(items[-1].desc, "Clear history")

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
