import random
import unittest

from ext_coverage import coverage
from ext_exposure import exposure
from test_ext_exposure import material, sample


def run(val, test, *, train=None, practice=(), reserved=(), diagnostic_words=()):
    return coverage([sample(91)] if train is None else train, val, test,
                    practice=practice, reserved=reserved, diagnostic_words=diagnostic_words)


class TestCoverage(unittest.TestCase):
    def test_equal_counts_and_balance_different_pairs(self):
        val = [sample(5), sample(0x8005)]
        test = [sample(8), sample(0x8009)]
        report = run(val, test)
        for part in ("validation", "test"):
            self.assertEqual(report[part]["remaining"]["balanced_capacity"], 2)
        self.assertEqual(report["validation"]["remaining"]["sign_pairs"], 1)
        self.assertEqual(report["test"]["remaining"]["sign_pairs"], 0)

    def test_all_edges_and_aliases(self):
        val = [sample(x) for x in (0, 0x7fff, 0x8000, 0xffff, 0x12340000)]
        val.append(sample(65535, y=12, cpu=68060))
        report = run(val, [sample(1)])
        self.assertEqual(report["validation"]["remaining"],
                         dict(distinct=4, positive=1, zero=1, negative=2,
                              edges=4, balanced_capacity=4, sign_pairs=2))
        self.assertEqual(report["unseen_upper_bound"]["edges"], 0)
        self.assertFalse(report["clearance"])

    def test_no_double_counting_or_cross_split_preference(self):
        rows = [sample(i) for i in range(1, 8)] + [sample(3, True)]
        report = run(rows, [sample(4), sample(9)], train=[sample(1, True)],
                     practice=[material(1, True), material(2, False)],
                     reserved=[sample(5, True), sample(6), sample(4)],
                     diagnostic_words=[1, 2, 3, 4, 5, 6, 7, 7])
        self.assertEqual(report["validation"]["removed"],
                         dict(training=1, practice=1, evaluation_menus=1,
                              shared_execution=1, reserved=2, diagnostics=1))
        self.assertEqual(report["validation"]["remaining"]["distinct"], 0)
        self.assertEqual(report["test"]["remaining"]["distinct"], 1)
        self.assertEqual(report["test"]["removed"]["shared_execution"], 1)

    def test_selection_only_and_unilateral_sign(self):
        r = run([sample(3, True)], [sample(3), sample(4), sample(5)])
        self.assertEqual(r["validation"]["initial"], 0)
        self.assertEqual(r["test"]["remaining"]["positive"], 2)
        self.assertEqual(r["test"]["remaining"]["balanced_capacity"], 0)

    def test_projected_pair_capacity_is_conservative(self):
        r = run([sample(0)], [sample(32768)], train=[sample(1)],
                diagnostic_words=[2, 3, 3, 32771])
        self.assertEqual(r["unseen_upper_bound"],
                         dict(words=65530, sign_pairs=32764, edges=2))

    def test_no_unseen_values(self):
        r = run([sample(3)], [sample(5)], diagnostic_words=list(range(65536)))
        self.assertEqual(r["unseen_upper_bound"], dict(words=0, sign_pairs=0, edges=0))

    def test_invalid_inputs(self):
        a = [sample(1)]
        for bad in ([False], [True], [-1], [65536], [1.0], ["2"], [1]*100000, None):
            with self.assertRaises(ValueError):
                run(a, a, diagnostic_words=bad)
        for kwargs in (dict(practice=[("arm64", {})]), dict(train=[]),
                       dict(reserved=[dict(a[0], answer="0")]), dict(practice=[None])):
            with self.assertRaises(ValueError):
                run(a, a, **kwargs)
        with self.assertRaises(ValueError):
            run(a, [])

    def test_independent_signed_byte_reference(self):
        rng = random.Random(2903)
        for _ in range(48):
            sources = []
            sets = []
            for _ in range(4):
                rows, nums, menus = [], set(), set()
                for _ in range(32):
                    word = rng.randrange(64) + rng.randrange(2)*32768
                    menu = rng.randrange(3) == 0
                    rows.append(sample(word | (rng.getrandbits(16) << 16), menu))
                    (menus if menu else nums).add(word)
                sources.append(rows)
                sets.append((nums, menus))
            train, val, test, old = sources
            report = run(val, test, train=train, reserved=old)
            blocked = set.union(*sets[0], *sets[3], sets[1][1], sets[2][1])
            for i, name in enumerate(("validation", "test"), 1):
                legacy = exposure(train, sources[i])
                part = report[name]
                self.assertEqual(part["initial"] - part["removed"]["training"],
                                 legacy["target_distinct"] - legacy["any_exposure"]["distinct"])
                kept = sets[i][0] - blocked - sets[3-i][0]
                signed = {int.from_bytes(w.to_bytes(2, "big"), "big", signed=True) for w in kept}
                expected = sum(n >= 0 and n - 32768 in signed for n in signed)
                self.assertEqual(part["remaining"]["sign_pairs"], expected)
                self.assertEqual(part["remaining"]["negative"], sum(n < 0 for n in signed))
                self.assertEqual(part["initial"], sum(part["removed"].values()) + len(kept))


if __name__ == "__main__":
    unittest.main()
