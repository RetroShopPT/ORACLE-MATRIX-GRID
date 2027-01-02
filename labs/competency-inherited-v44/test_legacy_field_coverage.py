"""Exercise fail-closed reporting and the independent bit-serial executable."""
import json
import os
import subprocess
import unittest

from legacy_field_coverage import coverage, generate, measure
from legacy_field_projection import expected, parse


def witness(cases):
    response = subprocess.check_output(
        [os.environ["LEGACY_FIELD_REFERENCE"]],
        input="".join(f"{word} {hi} {lo}\n" for word, hi, lo in cases).encode(),
        timeout=10,
    )
    return list(map(int, response.splitlines()))


class CoverageTests(unittest.TestCase):
    def setUp(self):
        self.ref = generate([], 91)

    def test_strict_seeds_and_budget(self):
        for bad in (None, True, 2**32, 0.1, -1, "1"):
            with self.assertRaises(ValueError):
                generate([], bad)
        for bad in (0, 529, False, 0.2, "50"):
            with self.assertRaises(ValueError):
                coverage(self.ref, 91, witness, limit=bad)

    def test_unverified_exclusions_fail(self):
        row = self.ref[0]
        for invalid in (None, {}, dict(row, answer=True), dict(row, answer="009"),
                        dict(row, domain="arm64"), dict(row, prompt="")):
            with self.assertRaises(ValueError):
                generate([invalid], 2)
        with self.assertRaises(ValueError):
            measure([], self.ref, witness)
        with self.assertRaises(ValueError):
            measure(self.ref, [], witness)

    def test_reference_disagreement_fails_on_either_bank(self):
        def fake(cases):
            values = [expected(*p) for p in cases]
            values[index] = bad
            return values
        for index in (0, -1):
            for bad in (-1, True, "0"):
                with self.assertRaisesRegex(ValueError, "independent mismatch"):
                    coverage(self.ref, 3, fake)
        for delta in (-1, 1):
            with self.assertRaisesRegex(ValueError, "cardinality"):
                coverage(self.ref, 4, lambda cases: [0] * (len(cases) + delta))

    def test_two_full_banks_and_shortfall(self):
        second = generate(self.ref, 91)
        blocked = self.ref + second
        d = coverage(blocked, 91, witness)
        self.assertEqual((d["exhausted"], d["shortfall"], d["available"]), (32, 32, 496))
        self.assertEqual(d["exclusive_geometries"], 496)
        self.assertEqual(d["independent_checked"], 1552)
        self.assertEqual(d["exclusive_widths"], 31)

    def test_same_size_comparison(self):
        control = measure(self.ref, self.ref[:500], witness)
        d = coverage(self.ref, 91, witness, limit=500)
        self.assertEqual(control["exclusive_geometries"], 0)
        self.assertEqual(d["exclusive_geometries"], 500)
        self.assertEqual(d["exclusive_offsets"], 32)
        self.assertEqual(d["exclusive_widths"], 32)
        self.assertEqual(d["independent_checked"], control["independent_checked"])
        self.assertEqual(d["reference_keys_sha256"], control["reference_keys_sha256"])
        self.assertNotEqual(d["candidate_keys_sha256"], control["candidate_keys_sha256"])
        self.assertEqual(d["baseline_colliding_rows"], 0)
        for flag in ("evaluation_admitted", "training", "full_corpus_clearance"):
            self.assertIs(d[flag], False)
        self.assertNotIn("prompt", json.dumps(d))
        self.assertNotIn("answer", json.dumps(d))

    def test_two_distinct_seeds_and_unused_bits(self):
        a = generate([], 1)
        b = generate([], 2)
        self.assertNotEqual(a, b)
        direct = list(map(parse, a))
        adjusted = list(map(parse, generate(a, 1)))
        for (x, hi, lo), (y, top, start) in zip(direct, adjusted):
            self.assertEqual((hi, lo), (top, start))
            self.assertEqual((x ^ y) & ~(((1 << (hi-lo+1))-1) << lo), 0)
            self.assertNotEqual(expected(x, hi, lo), expected(y, hi, lo))


if __name__ == "__main__":
    unittest.main()
