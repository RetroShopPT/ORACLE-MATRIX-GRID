import copy
import unittest
from bench_lsr_resume import run
from lsr_pairs import controls, digest
from lsr_resume import advance, inspect, plan


class Resume(unittest.TestCase):
    def setUp(self):
        self.x = controls([], 300, 613)
        self.spec = plan(self.x, ordered=digest(self.x), report="a"*64, weights="b"*64,
                         config="c"*64, revision="d"*40, method="e"*64)
        self.rows = []
        self.score = dict(total=20, baseline=12, candidate=11, exact_before=11,
                          exact_after=10, gains=3, regressions=4)
        for _ in range(3):
            self.step()

    def step(self):
        return advance(self.x, self.spec, self.rows, lambda _: self.score.copy(),
                       self.rows.append)

    def test_interruption(self):
        clean, restart, resume, final = run(self.x, b"01"*32768)
        self.assertEqual((clean, restart, resume), (600, 749, 609))
        self.assertEqual(final["score"]["candidate"], 600)

    def test_gap_duplicate_reorder(self):
        a,b,c = self.rows
        for rows in ([b], [a,c], [a,a], [a,c,b]):
            with self.assertRaises(ValueError):
                inspect(self.x, self.spec, rows)

    def test_anchor_detects_lost_tail(self):
        with self.assertRaises(ValueError):
            inspect(self.x, self.spec, self.rows[:-1], anchor=self.rows[-1]["sha256"])

    def test_changed_contract(self):
        for k in self.spec:
            with self.subTest(k=k), self.assertRaises(ValueError):
                inspect(self.x, dict(self.spec, **{k: 10}), self.rows)
        with self.assertRaises(ValueError):
            inspect(self.x[::-1], self.spec, self.rows)

    def test_bad_score(self):
        for edit in (dict(total=19), dict(candidate=True), dict(gains=-1),
                     dict(exact_after=12), dict(extra=0), dict(regressions=8),
                     dict(gains=9, regressions=10), dict(gains=12, regressions=13)):
            with self.assertRaises(ValueError):
                advance(self.x, self.spec, self.rows, lambda _: dict(self.score, **edit),
                        self.rows.append)
        self.assertEqual(len(self.rows), 3)

    def test_corrupt(self):
        for key in self.rows[0]:
            rows = copy.deepcopy(self.rows)
            if key == "score":
                rows[0][key]["exact_before"] = 10
            else:
                rows[0][key] = False
            with self.assertRaises(ValueError):
                inspect(self.x, self.spec, rows)

    def test_publication_failure(self):
        def reject(_):
            raise FileExistsError
        with self.assertRaises(FileExistsError):
            advance(self.x, self.spec, self.rows, lambda _: self.score, reject)
        self.assertEqual(self.step()["completed"], 80)

    def test_completed_is_idempotent(self):
        while len(self.rows) < 30:
            self.assertIsNone(inspect(self.x, self.spec, self.rows)["score"])
            self.step()
        result = advance(self.x, self.spec, self.rows, self.fail, self.fail)
        self.assertEqual(result["score"], {k:v*30 for k,v in self.score.items()})
        with self.assertRaises(ValueError):
            inspect(self.x, self.spec, self.rows + self.rows[:1])
