import importlib.machinery
import importlib.util
import os
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

tmp = tempfile.mkdtemp()
os.environ["XDG_CONFIG_HOME"] = os.path.join(tmp, "config")
path = os.path.join(os.path.dirname(__file__), "..", "lib", "scripts", "mbwl-colors")
spec = importlib.util.spec_from_loader("mbwl_colors", importlib.machinery.SourceFileLoader("mbwl_colors", path))
mc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mc)


@unittest.skipUnless(shutil.which("magick"), "needs ImageMagick")
@mock.patch.dict(os.environ, {"HOME": tmp})
class WpthumbTest(unittest.TestCase):
    def test_writes_the_mabox_thumbnail(self):
        img = os.path.join(tmp, "wall.png")
        subprocess.run(["magick", "-size", "800x300", "xc:red", img], check=True)
        out = os.path.join(tmp, ".config", "mabox", "wpthumb.png")
        mc.write_wpthumb(img)
        self.assertFalse(os.path.exists(out))
        os.makedirs(os.path.dirname(out))
        mc.write_wpthumb(img)
        size = subprocess.run(["magick", "identify", "-format", "%wx%h", out], capture_output=True, text=True, check=True).stdout
        self.assertEqual(size, "270x150")


if __name__ == "__main__":
    unittest.main()
