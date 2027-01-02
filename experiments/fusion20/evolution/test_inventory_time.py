from itertools import product
import unittest

from bench_inventory_time import measure
from inventory_time import bounds


class TestBounds(unittest.TestCase):
    def exact(self, rows):
        return bounds(rows, end_error=0, duration_error=0)

    def test_reference(self):
        self.assertEqual(measure(bounds), (1296, 420, 1296, 1296))

    def test_uncertainty(self):
        # Independent tick sets, all offsets within each error bound.
        for gap in range(-9, 10):
            rows = [(0, 5), (gap, 4)]
            union, parallel = bounds(rows, end_error=1, duration_error=1)
            for a, b, c, d in product((-1, 0, 1), repeat=4):
                first = set(range(a - 5 - b, a))
                second = set(range(gap + c - 4 - d, gap + c))
                for limits, ticks in ((union, first | second), (parallel, first & second)):
                    self.assertLessEqual(limits[0], len(ticks))
                    self.assertGreaterEqual(limits[1], len(ticks))

    def test_nested_and_touching(self):
        rows = [(8, 8), (6, 4), (5, 2), (10, 2)]
        for order in (rows, rows[::-1]):
            self.assertEqual(self.exact(order), ((10, 10), (4, 4)))

    def test_equal_spans_distinct_requests(self):
        self.assertEqual(self.exact([(3, 5)] * 4), ((5, 5), (5, 5)))

    def test_short(self):
        self.assertEqual(bounds([(9, 1)], end_error=1, duration_error=1),
                         ((0, 4), (0, 0)))

    def test_invalid(self):
        for rows in (None, {}, [], [1], [(1,)], [(False, 1)], [(1, True)],
                     [(1, 0)], [(1, -3)], [(1.0, 1)], [(1, 2)] * 10001):
            self.assertIsNone(self.exact(rows))
        for bad in (-1, True, 0.1, None):
            self.assertIsNone(bounds([(2, 1)], end_error=bad, duration_error=0))
            self.assertIsNone(bounds([(2, 1)], end_error=0, duration_error=bad))
