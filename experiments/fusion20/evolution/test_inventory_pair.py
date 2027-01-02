import unittest

from bench_inventory_pair import cases, previous, reference
from inventory_pair import pair_bounds


class PairTests(unittest.TestCase):
    def test_extrema(self):
        for rows, e, d in cases():
            result = pair_bounds(rows, e, d)
            self.assertEqual(result, reference(rows, e, d), (rows, e, d))
            for (lo, hi), (a, b) in zip(previous(rows, e, d), result):
                self.assertLessEqual(lo, a)
                self.assertGreaterEqual(hi, b)

    def test_offset_and_order(self):
        rows = [(0, 9000), (0, 4000)]
        self.assertEqual(pair_bounds(rows, 1000, 10), ((9000, 10010), (3000, 4010)))
        shifted = [(t + 10**18, d) for t, d in reversed(rows)]
        self.assertEqual(pair_bounds(rows, 1000, 10), pair_bounds(shifted, 1000, 10))

    def test_touch_and_separation(self):
        self.assertEqual(pair_bounds([(0, 3), (3, 3)], 0, 0), ((6, 6), (0, 0)))
        self.assertEqual(pair_bounds([(3, 2), (-9, 2)], 3, 1), ((4, 6), (0, 0)))

    def test_coincident_distinct_requests(self):
        self.assertEqual(pair_bounds([[1, 7], [1, 7]], 0, 0), ((7, 7), (7, 7)))

    def test_invalid(self):
        pair = [(1, 1)] * 2
        for bad in (None, True, 1.0, -1, "1"):
            self.assertIsNone(pair_bounds(pair, bad, 0))
            self.assertIsNone(pair_bounds(pair, 0, bad))
        for bad in (None, [], pair * 2, [(0, 0)] * 2, [[1]] * 2,
                    [(False, 1)] * 2, [(1, True)] * 2, [(2, -1)] * 2):
            self.assertIsNone(pair_bounds(bad, 0, 0))
