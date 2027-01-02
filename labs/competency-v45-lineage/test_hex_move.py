import unittest

from hex_move import paired_inputs, predict_pair, with_controls, compare
from move_word import panel
from paired_move import prompts


def ref(x, y):
    return int.from_bytes(x.to_bytes(4, "big")[:2] + y.to_bytes(4, "big")[2:], "big")


class HexTest(unittest.TestCase):
    def setUp(self):
        self.groups = panel([])
        self.cases = with_controls(self.groups)
        self.rows = [(x, y, x, ref(x, y)) for x, y in self.cases]

    def test_only_inputs_change(self):
        for x, y in [(0, 10), (4294967295, 0), *self.cases]:
            a, b = paired_inputs(x, y)
            self.assertEqual(a, prompts(x, y)[0])
            self.assertIn(f"w0=0x{x:08X}, w1=0x{y:08X}", b)
            self.assertEqual(a, b.replace(f"0x{x:08X}", str(x)).replace(f"0x{y:08X}", str(y)))

    def test_same_decimal_contract(self):
        for invalid in ("0x10", "0X10", "٣", "-1", "4294967296", True, None):
            self.assertEqual(predict_pair(0, 1, invalid, invalid), (0, 1, None, None))
        self.assertEqual(predict_pair(0, 1, " 0 ", "4294967295")[2:], (0, 4294967295))

    def test_copy_vs_bytes(self):
        s = compare(self.groups, self.rows)
        self.assertEqual((s["wins"], s["losses"]), (24, 0))
        a, b = s["decimal"], s["hexadecimal"]
        self.assertEqual((a["copied_wrong"], a["control_correct"], a["responsive"]), (24, 4, 0))
        self.assertEqual((b["correct"], b["control_correct"], b["both_correct"]), (24, 4, 12))
        self.assertEqual(compare(self.groups, [(x,y,b,a) for x,y,a,b in self.rows])["losses"], 24)

    def test_delta_is_insufficient(self):
        rows = [(x, y, b ^ 65536, b ^ 1) for x, y, a, b in self.rows]
        s = compare(self.groups, rows)
        for key in ("decimal", "hexadecimal"):
            self.assertEqual((s[key]["correct_delta"], s[key]["both_correct"]), (12, 0))
        self.assertEqual(s["decimal"]["preserve_error"], 24)
        self.assertEqual(s["hexadecimal"]["insert_error"], 24)

    def test_missing_predictions(self):
        s = compare(self.groups, [(x,y,None,None) for x,y in self.cases])["hexadecimal"]
        self.assertEqual((s["invalid"], s["responsive"], s["control_invalid"]), (24, 0, 4))

    def test_reject_drift(self):
        r = self.rows
        for bad in (r[:-1], r + r[:1], r[::-1], [(*r[0][:3], False)] + r[1:]):
            with self.assertRaises(ValueError):
                compare(self.groups, bad)
        for bad in (self.groups[:-1], self.groups[:1]*6, [self.groups[0][::-1], *self.groups[1:]]):
            with self.assertRaises(ValueError):
                with_controls(bad)
