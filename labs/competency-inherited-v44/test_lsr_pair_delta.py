import random
import unittest

from bench_lsr_pair_delta import benchmark, oracle, reference
from lsr_pair_delta import paired_delta, _interval
import test_lsr_receipts as fx


class PairDelta(unittest.TestCase):
    def test_exhaustive(self):
        self.assertEqual(benchmark(), dict(groups=30000, tighter=14631, exact_old=7710,
                         exact_new=21621, signed_old=8376, signed_new=11952, unsafe=0, wider=0))

    def test_other_partitions_and_symmetry(self):
        rng = random.Random(901)
        for width in (1, 2, 3, 6):
            order = rng.sample(range(6), 6)
            for scores, lo, hi in oracle(order, width):
                a, b = reference(order, width, scores)
                x, y = _interval(order, width, scores)
                self.assertTrue(a <= x <= lo <= hi <= y <= b)
                swapped = [dict(s, baseline=s["candidate"], candidate=s["baseline"],
                                gains=s["regressions"], regressions=s["gains"]) for s in scores]
                self.assertEqual(_interval(order, width, swapped), (-y, -x))

    def test_floor_difference_can_mislead(self):
        # Both systems have two correct rows in four. They could complete
        # different numbers of pairs despite identical marginal minima.
        scores = [dict(total=4, baseline=2, candidate=2, gains=1, regressions=1,
                       exact_before=0, exact_after=0)]
        self.assertEqual(_interval(range(4), 4, scores), (-1, 1))
        self.assertEqual(_interval(range(4), 4, [dict(scores[0], gains=0, regressions=0)]), (0, 0))

    def test_shuffled_full_size(self):
        rng = random.Random(118)
        for _ in range(25):
            order = rng.sample(range(600), 600)
            before, after = [{x for x in order if rng.randrange(2)} for _ in range(2)]
            def pairs(hits):
                return sum(x % 2 == 0 and x+1 in hits for x in hits)
            rows = []
            for i in range(0,600,20):
                a, b = before.intersection(order[i:i+20]), after.intersection(order[i:i+20])
                rows.append(dict(total=20, baseline=len(a), candidate=len(b), gains=len(b-a),
                                 regressions=len(a-b), exact_before=0, exact_after=0))
            lo, hi = _interval(order, 20, rows)
            self.assertTrue(lo <= pairs(after) - pairs(before) <= hi)

    def test_receipts(self):
        f = fx.Receipts()
        f.setUp()
        def run(corrupt=False):
            data = list(map(fx.raw, f.blocks))
            pins = list(map(fx.pin, data))
            if corrupt:
                data[1] += b" "
            return paired_delta(f.x, f.spec, data, pins=pins, anchor=f.state["tip"],
                                plan_hash="1"*64, batch=4)
        self.assertIsNone(run())
        with self.assertRaises(ValueError):
            run(True)
        for i in range(3, 30):
            f.step(i)
        self.assertEqual(run(), (-120, 90))
        with self.assertRaises(ValueError):
            run(True)

    def test_invalid_transitions(self):
        with self.assertRaises(ValueError):
            _interval([0,1], 2, [dict(total=2, baseline=1, candidate=1, gains=1,
                                      regressions=0, exact_before=0, exact_after=0)])
