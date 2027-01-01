import unittest

from bench_lsr_complement import prior
from bench_lsr_pair_delta import oracle
from bench_lsr_partner import compare, full_scale
from lsr_complement import _intersect, complement_delta
import test_lsr_receipts as fx


class ComplementTests(unittest.TestCase):
    def test_exact_oracle(self):
        result, first = compare(prior, _intersect)
        self.assertEqual(result, dict(groups=30000, exact_old=29532, exact_new=29600,
                         signed_old=15136, signed_new=15136, unsafe=0, wider=0, narrower=68))
        self.assertEqual(first[2:], ((-1, 1), (-1, 0), (-1, 0)))

    def test_scale(self):
        self.assertEqual(full_scale(prior, _intersect),
                         dict(groups=60, narrower=0, unsafe=0, wider=0))

    def test_other_widths(self):
        order = (4, 0, 3, 5, 1, 2)
        for width in (1, 3, 6):
            for scores, lo, hi in oracle(order, width):
                a, b = prior(order, width, scores)
                x, y = _intersect(order, width, scores)
                self.assertTrue(a <= x <= lo <= hi <= y <= b)
                swapped = [dict(s, baseline=s["candidate"], candidate=s["baseline"],
                                gains=s["regressions"], regressions=s["gains"]) for s in scores]
                self.assertEqual(_intersect(order, width, swapped), (-y, -x))

    def test_incomplete_or_corrupt(self):
        f = fx.Receipts()
        f.setUp()
        def run():
            data = list(map(fx.raw, f.blocks))
            pins = list(map(fx.pin, data))
            def evaluate():
                return complement_delta(f.x, f.spec, data, pins=pins, anchor=f.state["tip"],
                                        plan_hash="1"*64, batch=4)
            value = evaluate()
            data[-1] += b" "
            with self.assertRaises(ValueError):
                evaluate()
            return value
        self.assertIsNone(run())
        for i in range(3, 30):
            f.step(i)
        lo, hi = run()
        self.assertTrue(-120 <= lo <= hi <= 90)

    def test_invalid_counts(self):
        with self.assertRaises(ValueError):
            _intersect((0, 1), 2, [dict(total=2, baseline=1, candidate=1, gains=True,
                                        regressions=1, exact_before=0, exact_after=0)])
