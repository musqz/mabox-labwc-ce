import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib", "mbwl-menu"))
from mbwl_menu.csvparse import parse  # noqa: E402
from mbwl_menu.window import GAP, far_column, place_columns, switch_state  # noqa: E402


class PlaceColumnsTest(unittest.TestCase):
    def place(self, n, room, height=1000, y0=0, up=False):
        return place_columns([200] * n, [100] * n, [20] * n, room, height, y0, up)

    def test_side_by_side_while_they_fit(self):
        self.assertEqual(self.place(2, 1000), ([0, 200 + GAP], [0, 20]))

    def test_goes_under_the_parent_without_room(self):
        offs, ys = self.place(3, 450)
        self.assertEqual((offs, ys), ([0, 202, 202], [0, 20, 120 + GAP]))
        self.assertEqual(far_column(offs, [200] * 3), 2)

    def test_goes_above_the_parent_in_a_menu_that_opens_upward(self):
        self.assertEqual(self.place(3, 450, y0=900, up=True), ([0, 202, 202], [900, 900, 800 - GAP]))

    def test_overlaps_the_first_when_no_spot_is_free(self):
        self.assertEqual(self.place(2, 300, height=110)[0], [0, 0])


class SwitchTest(unittest.TestCase):
    def test_a_leading_mark_becomes_a_switch(self):
        on, off, plain = parse("◉ Power,x,,,toggle=1\n☐  Shadow,x\nPlain,x\n")["root"]
        self.assertEqual([switch_state(i) for i in (on, off, plain)], [(True, "Power"), (False, "Shadow"), (None, "Plain")])


if __name__ == "__main__":
    unittest.main()
