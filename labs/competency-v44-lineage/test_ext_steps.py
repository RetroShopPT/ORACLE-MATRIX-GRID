import unittest
from ext_steps import compare, grade, pairs, trace


class TestExtSteps(unittest.TestCase):
    def test_independent_bytes(self):
        for b in range(256):
            signed = int.from_bytes(bytes([b]), "big", signed=True)
            w = int.from_bytes(signed.to_bytes(2, "big", signed=True), "big")
            correct = (b, int(signed < 0), signed, w)
            for hi in (0, 0x55AAFF, 0xFFFFFF):
                x = (hi << 8) | b
                self.assertEqual(trace(x), correct)
                self.assertEqual(compare(x, w, correct),
                                 ((True, "unobserved"), (True, "consistent")))

    def test_each_field_and_cascades(self):
        for x in (0xFFFFFF00, 127, 128, 255):
            w = trace(x)[-1]
            for mask in range(1, 16):
                altered = [value ^ ((mask >> i) & 1) for i, value in enumerate(trace(x))]
                first = (mask & -mask).bit_length() - 1
                name = ("byte", "sign", "signed", "word")[first]
                exact = mask < 8
                self.assertEqual(compare(x, w, altered),
                                 ((exact, "unobserved"), (exact, name)))

    def test_wrong_extension(self):
        self.assertEqual(grade(128, 65408, (128, 0, 128, 128)), (False, "sign"))
        self.assertEqual(grade(128, 65408, (128,)), (False, "unobserved"))
        self.assertEqual(grade(128, 65408, (128, 1, -128, -128)), (False, "word"))

    def test_invalid_evidence(self):
        for row in (None, (), (0, 0), (0, 0, 0), (0, 0, 0, 0, 0),
                    [False], [0.0], ["0"], (0, False, 0, 0)):
            with self.assertRaises(ValueError):
                grade(0, 0, row)
        for ref in (0, True, 1.0, "1"):
            with self.assertRaises(ValueError):
                grade(1, ref, (1,))
        for x in (2**32, -1, True):
            with self.assertRaises(ValueError):
                trace(x)
        with self.assertRaises(ValueError):
            compare(0, 0, (0,))

    def test_pair_blocking(self):
        blocked = {0, 1, 129, 255}
        rows = pairs(blocked)
        self.assertEqual(rows, pairs(frozenset(blocked)))
        self.assertEqual(len(rows), 250)
        self.assertEqual(len(set(x % 256 for x in rows)), 250)
        for x, y in zip(rows[::2], rows[1::2]):
            self.assertEqual(x ^ y, 128)
            self.assertTrue(x % 256 < 128 <= y % 256)
            self.assertTrue(blocked.isdisjoint([x % 256, y % 256]))

    def test_insufficient_evidence(self):
        for blocked in (None, set(), [1], {False}, {-1}, {256}, set(range(128))):
            with self.assertRaises(ValueError):
                pairs(blocked)
