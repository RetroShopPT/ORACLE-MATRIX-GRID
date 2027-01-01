import random
import unittest

from bench_lsr_pair_delta import oracle
from bench_lsr_partner import compare, full_scale
from lsr_partner import _refine, partner_delta
from lsr_pair_delta import _interval
import test_lsr_receipts as fx


class PartnerTests(unittest.TestCase):
    def test_exhaustive(self):
        result, first = compare()
        self.assertEqual(result, dict(groups=30000, exact_old=21621, exact_new=29476,
                         signed_old=11952, signed_new=15136, unsafe=0, wider=0, narrower=7869))
        self.assertEqual(first[2:], ((-1, 0), (0, 0), (0, 0)))

    def test_full_size(self):
        self.assertEqual(full_scale(), dict(groups=60, narrower=5, unsafe=0, wider=0))

    def test_partitions(self):
        rng = random.Random(901)
        for width in (1, 2, 3, 6):
            order = rng.sample(range(6), 6)
            for scores, lo, hi in oracle(order, width):
                a, b = _interval(order, width, scores)
                x, y = _refine(order, width, scores)
                self.assertTrue(a <= x <= lo <= hi <= y <= b)
                swapped = [dict(s, baseline=s["candidate"], candidate=s["baseline"],
                                gains=s["regressions"], regressions=s["gains"]) for s in scores]
                self.assertEqual(_refine(order, width, swapped), (-y, -x))

    def test_receipts(self):
        f = fx.Receipts()
        f.setUp()
        def run(corrupt=False):
            data = list(map(fx.raw, f.blocks))
            pins = list(map(fx.pin, data))
            if corrupt:
                data[1] += b" "
            return partner_delta(f.x, f.spec, data, pins=pins, anchor=f.state["tip"],
                                 plan_hash="1"*64, batch=4)
        self.assertIsNone(run())
        with self.assertRaises(ValueError):
            run(True)
        for i in range(3, 30):
            f.step(i)
        low, high = run()
        self.assertTrue(-120 <= low <= high <= 90)
        with self.assertRaises(ValueError):
            run(True)

    def test_bad_width(self):
        with self.assertRaises(ValueError):
            _refine(range(22), 22, [])
