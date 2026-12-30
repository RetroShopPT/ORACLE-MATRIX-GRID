"""Public synthetic controls, excluded from any model evaluation."""
from itertools import product
from random import Random
import unittest

from ext_coverage import coverage
from test_ext_exposure import material, sample


def run(validation, test=None, **options):
    params = dict(train=[sample(101)], practice=[], reserved=[],
                  diagnostic_words=[], controlled=True)
    params.update(options)
    return coverage(validation=validation, test=[sample(102)] if test is None else test,
                    **params)


class ContextTest(unittest.TestCase):
    def test_isolate_each_field(self):
        for cpu, upper, other in product(range(2), repeat=3):
            with self.subTest(cpu=cpu, upper=upper, other=other):
                rows = [sample(5), sample((upper << 16) | 0x8005,
                                         cpu=68000 + cpu*10, y=other)]
                part = run(rows)["validation"]
                self.assertEqual(part["remaining"]["sign_pairs"], 1)
                ok = int(not (cpu or upper or other))
                self.assertEqual(part["sign_pair_context"],
                                 dict(controlled=ok, different_context=1-ok))

    def test_witness_must_be_joint(self):
        rows = [sample(1), sample(0x8001, cpu=68010),
                sample(0x18001), sample(0x8001, y=9)]
        self.assertEqual(run(rows)["validation"]["sign_pair_context"]["controlled"], 0)

    def test_aliases_and_order(self):
        rows = [sample(6, y=2), sample(6), sample(0x8006),
                sample(0x8006, y=2), sample(6, cpu=68060)]
        for order in (rows, list(reversed(rows)), rows * 2):
            self.assertEqual(run(order)["validation"]["sign_pair_context"],
                             dict(controlled=1, different_context=0))

    def test_exclude_either_half_from_all_sources(self):
        rows = [sample(11), sample(0x800b)]
        for w in (11, 0x800b):
            for source in (dict(train=[sample(w)]), dict(test=[sample(w)]),
                           dict(test=[sample(w, True)]), dict(diagnostic_words=[w]),
                           dict(practice=[material(w, False)]), dict(reserved=[sample(w)])):
                r = run(rows, **source)
                self.assertEqual(r["validation"]["sign_pair_context"],
                                 dict(controlled=0, different_context=0))
                self.assertFalse(r["clearance"])

    def test_edges_and_isolation(self):
        r = run([sample(0), sample(32768)], [sample(0xffff), sample(32767)])
        for k in ("validation", "test"):
            self.assertEqual(r[k]["sign_pair_context"]["controlled"], 1)
        r = run([sample(0)], [sample(32768)])
        for k in ("validation", "test"):
            self.assertEqual(r[k]["sign_pair_context"]["controlled"], 0)

    def test_no_implicit_mode_or_invalid_label(self):
        with self.assertRaises(ValueError):
            run([sample(0)], controlled=1)
        with self.assertRaises(ValueError):
            run([sample(3), dict(sample(32771), answer="3")])
        self.assertNotIn("sign_pair_context", run([sample(0)], controlled=False)["test"])

    def test_independent_pairwise_oracle(self):
        rng = Random(3781)
        for _ in range(50):
            inputs = [(rng.choice((68000, 68030, 68060)),
                       rng.randrange(3)*65536 + rng.randrange(2)*32768 + rng.randrange(8),
                       rng.randrange(4)) for _ in range(60)]
            expected = {x % 32768 for c,x,y in inputs for d,u,v in inputs
                        if c == d and y == v and x ^ u == 32768}
            rows = [sample(x, cpu=c, y=y) for c,x,y in inputs]
            part = run(rows)["validation"]
            self.assertEqual(part["sign_pair_context"]["controlled"], len(expected))
            self.assertEqual(sum(part["sign_pair_context"].values()),
                             part["remaining"]["sign_pairs"])

    def test_complete_suffix_domain(self):
        # Split the sweep so the two compulsory sentinel rows stay outside it.
        for start in (0, 16384):
            sentinel = 16384 - start
            rows = []
            for suffix in range(start, start + 16384):
                x = (suffix << 16) | suffix
                y = 2**32 - 1 - suffix
                rows.append(sample(x, y=y))
                variant = suffix % 4
                rows.append(sample((x | 32768) ^ ((variant == 1) << 16),
                                   y=y ^ (variant == 2),
                                   cpu=68010 if variant == 3 else 68000))
            stats = run(rows, train=[sample(sentinel)],
                        test=[sample(sentinel + 1)])["validation"]
            self.assertEqual(stats["remaining"]["sign_pairs"], 16384)
            self.assertEqual(stats["sign_pair_context"],
                             dict(controlled=4096, different_context=12288))
