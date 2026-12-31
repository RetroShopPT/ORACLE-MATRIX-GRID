import unittest
from lsr_exclusions import audit, digest


class Exclusions(unittest.TestCase):
    def setUp(self):
        self.x = [65539, 0, 5, 1, 65538, 4]

    def run_audit(self, sources, xs=None):
        data = self.x if xs is None else xs
        return audit(data, sources, expected=digest(data), seed=33)

    def test_single_half_alias(self):
        old = self.x.copy()
        ys, r = self.run_audit({"practice": [2]})
        self.assertEqual(self.x, old)
        self.assertEqual([i for i in range(6) if old[i] != ys[i]], [0,4])
        self.assertEqual(ys[0] ^ ys[4], 1)
        self.assertEqual([x % 2 for x in old], [y % 2 for y in ys])
        self.assertEqual((r["direct_hits"], r["replaced_pairs"], r["retained"]), (1,1,4))
        self.assertFalse(r["admitted"])

    def test_deduplicate_across_sources(self):
        ys, r = self.run_audit({"a":[1,1,65536], "b":[0,1]})
        self.assertEqual((r["direct_hits"],r["replaced_pairs"]), (2,1))
        self.assertEqual(r["sources"]["a"], dict(rows=3, words=2, hits=2))
        self.assertEqual(ys, self.run_audit({"b":[1,0]})[0])

    def test_clean_idempotent(self):
        sources = {"bank":[0,2,4,8]}
        ys, r = self.run_audit(sources)
        zs, s = self.run_audit(sources, ys)
        self.assertEqual(zs,ys)
        self.assertEqual(s["after"],r["after"])
        self.assertEqual(s["direct_hits"],0)
        self.assertEqual(r["retained"],0)

    def test_invalid_frozen_input(self):
        for xs in ([], [0], [1,65536], [0,1,65536,65537], [False,1], [1,2]):
            with self.assertRaises(ValueError):
                self.run_audit({"a":[0]}, xs)

    def test_fail_closed(self):
        for bad in ({}, {"a":None}, {"b":[True]}, {"a":[-1]}, {"a":[2**32]},
                    {"a":list(range(0,65536,2))}):
            with self.assertRaises(ValueError):
                self.run_audit(bad)
        with self.assertRaises(ValueError):
            audit(self.x[::-1], {"a":[0]}, expected=digest(self.x), seed=33)
