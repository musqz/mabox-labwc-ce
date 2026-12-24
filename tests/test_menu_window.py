import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib", "mbwl-menu"))
from mbwl_menu.csvparse import parse  # noqa: E402
from mbwl_menu.window import GAP, column_offsets, far_column, switch_state  # noqa: E402


class ColumnOffsetsTest(unittest.TestCase):
    def test_side_by_side_while_they_fit(self):
        self.assertEqual(column_offsets([200, 200], 1000), [0, 200 + GAP])

    def test_flips_to_the_other_side_of_the_parent(self):
        self.assertEqual(column_offsets([200, 200, 200], 450, 300), [0, 202, -202])

    def test_goes_behind_the_first_column_when_full(self):
        offs = column_offsets([200] * 5, 700, 500)
        self.assertEqual(offs, [0, 202, 404, -202, -404])
        self.assertEqual(far_column(offs, [200] * 5), 3)

    def test_overlaps_the_first_when_no_spot_is_free(self):
        self.assertEqual(column_offsets([200] * 4, 700), [0, 202, 404, 0])
        self.assertEqual(column_offsets([200, 200], 300), [0, 0])


class SwitchTest(unittest.TestCase):
    def test_a_leading_mark_becomes_a_switch(self):
        on, off, plain = parse("◉ Power,x,,,toggle=1\n☐  Shadow,x\nPlain,x\n")["root"]
        self.assertEqual([switch_state(i) for i in (on, off, plain)], [(True, "Power"), (False, "Shadow"), (None, "Plain")])


if __name__ == "__main__":
    unittest.main()
