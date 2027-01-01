import unittest

from bench_lsr_fixed import compare, full_scale
from bench_lsr_pair_delta import oracle
from lsr_partner import _refine


class FixedTests(unittest.TestCase):
    def test_receipt_summaries(self):
        results, first = compare()
        self.assertEqual(results, dict(groups=30000, exact_old=29476, exact_new=29532,
                         signed_old=15136, signed_new=15136, unsafe=0, wider=0, narrower=64))
        self.assertEqual(first[2:], ((-3, -1), (-2, -1), (-2, -1)))

    def test_full_size(self):
        self.assertEqual(full_scale(), dict(groups=60, narrower=2, unsafe=0, wider=0))

    def test_unseen_triangle_and_reversal(self):
        for width in (1, 2, 3, 6):
            order = (0, 2, 3, 4, 5, 1)
            for scores, lo, hi in oracle(order, width):
                a, b = _refine(order, width, scores)
                x, y = _refine(order, width, scores, assign_fixed=True)
                self.assertTrue(a <= x <= lo <= hi <= y <= b)
                swapped = [dict(s, baseline=s["candidate"], candidate=s["baseline"],
                                gains=s["regressions"], regressions=s["gains"]) for s in scores]
                self.assertEqual(_refine(order, width, swapped, assign_fixed=True), (-y, -x))
