import unittest

from bench_execution_bounds import measure, separate
from execution_bounds import bounds, execution_delta
from test_v45_semantic_audit import row
from v45_semantic_audit import OPS


class ExecutionBounds(unittest.TestCase):
    def setUp(self):
        self.score = dict(total=10, baseline=3, candidate=4, regressions=0)
        self.rows = []
        for i in range(10):
            options = list(OPS.values())[:4] if i >= 3 else None
            item = row("ADD.L D1,D0", i, 1, options, 1 if options else i+1)
            self.rows.append(dict(item, id=str(i), split="test"))

    def test_exhaustive(self):
        self.assertEqual(measure(separate), (1519, 512, 0))
        self.assertEqual(measure(bounds), (1519, 0, 0))

    def test_one_gain_unspecified_family(self):
        self.assertEqual(separate(self.score, 3), (-3, 3))
        self.assertEqual(execution_delta(self.score, self.rows),
                         dict(execution_rows=3, minimum=0, maximum=1, gain_required=False))

    def test_forced_change(self):
        self.assertEqual(bounds(dict(self.score, baseline=0, candidate=9), 3), (2, 3))
        self.assertEqual(bounds(dict(self.score, baseline=9, candidate=0, regressions=9), 3), (-3, -2))

    def test_edges(self):
        self.assertEqual(bounds(self.score, 0), (0, 0))
        self.assertEqual(bounds(self.score, 10), (1, 1))

    def test_invalid_counts(self):
        for change in (dict(total=True), dict(candidate=4.0), dict(regressions=-1),
                       dict(regressions=4), dict(candidate=11), dict(baseline=9)):
            with self.assertRaises(ValueError):
                bounds(dict(self.score, **change), 3)

    def test_bad_rows(self):
        for change in (dict(split="train"), dict(split="validation"), dict(id="1"),
                       dict(answer="99"), dict(family="translate")):
            with self.assertRaises(ValueError):
                execution_delta(self.score, [dict(self.rows[0], **change)] + self.rows[1:])
        with self.assertRaises(ValueError):
            execution_delta(self.score, self.rows[:-1])
