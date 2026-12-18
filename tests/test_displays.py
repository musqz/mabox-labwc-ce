import importlib.machinery
import importlib.util
import os
import unittest

path = os.path.join(os.path.dirname(__file__), "..", "lib", "scripts", "mbwl-displays")
spec = importlib.util.spec_from_loader("mbwl_displays", importlib.machinery.SourceFileLoader("mbwl_displays", path))
disp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(disp)

SAMPLE = """DP-1 "Dell Inc. DELL P2414H 36WJX51Q693L (DP-1)"
  Make: Dell Inc.
  Model: DELL P2414H
  Serial: 36WJX51Q693L
  Enabled: yes
  Modes:
    1920x1080 px, 60.000000 Hz (preferred, current)
    1600x900 px, 60.000000 Hz
  Position: 2560,180
  Transform: normal
  Scale: 1.000000
HDMI-A-2 "Philips PHL 275E1 0x1 (HDMI-A-2)"
  Make: Philips
  Model: PHL 275E1
  Serial: 0x1
  Enabled: no
  Modes:
    2560x1440 px, 59.951000 Hz (preferred)
  Position: 0,0
  Transform: 90
  Scale: 1.500000
"""


class DisplaysTest(unittest.TestCase):
    def test_parse_and_profile(self):
        outs = disp.parse(SAMPLE)
        self.assertEqual([o["id"] for o in outs], ["Dell Inc. DELL P2414H 36WJX51Q693L", "Philips PHL 275E1 0x1"])
        name, block = disp.profile(outs)
        self.assertIn('output "Dell Inc. DELL P2414H 36WJX51Q693L" mode 1920x1080@60Hz position 2560,180 scale 1 transform normal', block)
        self.assertIn('output "Philips PHL 275E1 0x1" disable', block)
        self.assertTrue(name.startswith("mbwl-"))

    def test_write_replaces_own_block_only(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            disp.CONF = os.path.join(d, "kanshi", "config")
            os.makedirs(os.path.dirname(disp.CONF))
            with open(disp.CONF, "w") as fh:
                fh.write("profile mine {\n\toutput X disable\n}\n")
            name, block = disp.profile(disp.parse(SAMPLE))
            disp.write(name, block)
            disp.write(name, block)
            text = open(disp.CONF).read()
        self.assertEqual(text.count("profile mine"), 1)
        self.assertEqual(text.count(f"profile {name}"), 1)


if __name__ == "__main__":
    unittest.main()
