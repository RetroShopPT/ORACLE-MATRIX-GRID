"""Synthetic, in-memory checks using binary string slices as an independent oracle."""
from collections import Counter
import re
import unittest

import legacy_field_coverage as m


GEOMETRIES = {(lo + width - 1, lo) for width in range(1, 33)
              for lo in range(33 - width)}
PROMPT = re.compile(r"M68K: Extract bits ([0-9]{1,2})\.\.([0-9]{1,2}) "
                    r"inclusive of ([0-9]{1,10}) \(LSB=0\)\.")


def field(hi, lo, value, outside="0"):
    bits = outside * (31 - hi) + format(value, f"0{hi-lo+1}b") + outside * lo
    assert len(bits) == 32
    return dict(domain="m68k", family="field",
                prompt=f"M68K: Extract bits {hi}..{lo} inclusive of {int(bits, 2)} (LSB=0).",
                answer=str(value))


class IndependentCoverage(unittest.TestCase):
    def decode(self, row):
        self.assertIsInstance(row, dict)
        self.assertEqual(set(row), {"domain", "family", "prompt", "answer"})
        self.assertEqual((row["domain"], row["family"]), ("m68k", "field"))
        match = PROMPT.fullmatch(row["prompt"])
        self.assertIsNotNone(match)
        hi, lo, word = map(int, match.groups())
        self.assertEqual(match.groups(), (str(hi), str(lo), str(word)))
        self.assertIn((hi, lo), GEOMETRIES)
        self.assertLess(word, 2**32)
        value = int(f"{word:032b}"[31-hi:32-lo], 2)
        self.assertIs(type(row["answer"]), str)
        self.assertEqual(row["answer"], str(value))
        return hi, lo, value

    def check_generation(self, exclusions, seed):
        blocked = {self.decode(row) for row in exclusions}
        counts = Counter((hi, lo) for hi, lo, value in blocked)
        available = {g for g in GEOMETRIES if counts[g] < 2**(g[0]-g[1]+1)}
        rows = m.generate(iter(exclusions), seed)
        self.assertIsInstance(rows, list)
        keys = [self.decode(row) for row in rows]
        self.assertEqual(Counter((hi, lo) for hi, lo, value in keys), Counter(available))
        self.assertTrue(blocked.isdisjoint(keys))
        return rows

    def test_inclusive_coverage_seed_endpoints(self):
        for seed in (0, 2**32 - 1):
            with self.subTest(seed=seed):
                self.assertEqual(len(self.check_generation([], seed)), 528)

    def test_exclude_every_previous_value_with_changed_exterior(self):
        blocked = []
        for iteration in range(5):
            with self.subTest(iteration=iteration):
                rows = self.check_generation(blocked, 31763)
                for row in rows:
                    hi, lo, value = self.decode(row)
                    alias = field(hi, lo, value, "1")
                    if alias == row:
                        alias = field(hi, lo, value, "0")
                    blocked.append(alias)

    def test_one_remaining_at_low_middle_and_high_positions(self):
        for hi, lo, missing in ((8, 0, 0), (22, 12, 731), (31, 24, 255)):
            with self.subTest(hi=hi, lo=lo):
                blocked = [field(hi, lo, v, str(v % 2))
                           for v in range(2**(hi-lo+1)) if v != missing]
                rows = self.check_generation(blocked, 0xD03F)
                self.assertIn((hi, lo, missing), map(self.decode, rows))

    def test_skip_only_fully_exhausted_positions(self):
        exhausted = [(0, 0), (31, 31), (17, 16), (11, 6), (31, 23)]
        blocked = [field(hi, lo, v) for hi, lo in exhausted
                   for v in range(2**(hi-lo+1))]
        self.assertEqual(len(self.check_generation(blocked, 73)), 528 - len(exhausted))

    def test_alias_multiplicity_does_not_exhaust_single_bits(self):
        blocked = [field(i, i, i % 2, outside) for i in range(32)
                   for outside in ("0", "1")]
        self.assertEqual(len(self.check_generation(blocked * 3, 92)), 528)

    def test_stable_with_reordered_duplicate_exclusions(self):
        seed = 0xAFC00A
        blocked = self.check_generation([], seed)
        expected = self.check_generation(blocked, seed)
        changed = list(reversed(blocked)) + blocked[::3] + blocked[::5]
        self.assertEqual(self.check_generation(changed, seed), expected)


if __name__ == "__main__":
    unittest.main()
