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

    def test_exact_direction_at_600_rows(self):
        # Ten independent groups. One block of regressions, one of gains
        # and a mixed block with g gains. Five internal pairs on either
        # uniform side cancel. Of the 10 rows paired to the gain side,
        # let h be gains. On the other side 10-(g-h) are regressions.
        # The group contributes h-(10-g+h) = g-10 in every arrangement.
        order, scores = [], []
        for i in range(10):
            k = 60 * i
            order.extend(range(k, k+20, 2))
            order.extend(range(k+40, k+50))
            order.extend(range(k+20, k+40, 2))
            order.extend(range(k+50, k+60))
            order.extend(range(k+1, k+40, 2))
            for g in (0, 20, 2*i):
                scores.append(dict(total=20, baseline=20-g, candidate=g, gains=g,
                                   regressions=20-g, exact_before=0, exact_after=0))
        expected = sum(2*i - 10 for i in range(10))
        self.assertEqual(_refine(order, 20, scores), (-55, 35))
        self.assertEqual(_refine(order, 20, scores, assign_fixed=True), (expected, expected))
