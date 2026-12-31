import random
import unittest

from bench_lsr_pair_floor import benchmark, oracle, pooled
from lsr_pair_floor import _minimum, paired_floor
from lsr_pairs import controls
import test_lsr_receipts as fixtures


class PairFloor(unittest.TestCase):
    def test_exhaustive(self):
        self.assertEqual(benchmark(pooled), (243, 155, 0))
        self.assertEqual(benchmark(_minimum), (243, 243, 0))

    def test_unseen_orders(self):
        rng = random.Random(7731)
        for width in (1, 2, 3, 6):
            xs = rng.sample(range(6), 6)
            for counts, expected in oracle(xs, width).items():
                self.assertEqual(_minimum(xs, width, counts), expected)

    def test_same_total_different_floor(self):
        self.assertEqual(_minimum(range(4), 2, [1, 1]), 0)
        self.assertEqual(_minimum(range(4), 2, [2, 0]), 1)
        self.assertEqual(_minimum([0,2,1,3], 2, [2, 0]), 0)

    def test_reassignment(self):
        # The second block needs pair 0. Move the first choice to pair 1.
        self.assertEqual(_minimum([0,2,1,4,3,5], 2, [1,2,0]), 0)

    def test_malformed(self):
        for order, width, counts in [([0,0],2,[1]), ([0,3],2,[1]),
                                     ([0,1,65536,65537],2,[1,1]), ([0,1],1,[1]),
                                     ([0,1],2,[True]), ([0,1],2,[3]), ([0,1],2,[-1])]:
            with self.assertRaises(ValueError):
                _minimum(order, width, counts)

    def test_full_size(self):
        xs = controls([], 300, 567)
        self.assertEqual(_minimum(xs,20,[20]*30), 300)
        self.assertEqual(_minimum(xs,20,[0]*30), 0)
        self.assertEqual(_minimum(xs,20,[10]*30), 0)

    def test_receipt_guard(self):
        f = fixtures.Receipts()
        f.setUp()

        def run(change=False):
            data = list(map(fixtures.raw, f.blocks))
            pins = list(map(fixtures.pin, data))
            if change:
                data[-1] += b" "
            return paired_floor(f.x, f.spec, data, pins=pins, anchor=f.state["tip"],
                                plan_hash="1"*64, batch=4)

        self.assertIsNone(run())
        with self.assertRaises(ValueError):
            run(True)
        for i in range(3,30):
            f.step(i)
        self.assertEqual(run(), dict(baseline=60, candidate=30, exact_before=30, exact_after=0))
        with self.assertRaises(ValueError):
            run(True)
