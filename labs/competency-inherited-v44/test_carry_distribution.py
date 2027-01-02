"""Capacity at the carry boundary, using the synthetic five-generation chain."""
import random
import unittest

import test_diagnostic_exposure as history
from carry_quota import capacity
from commutative_carry_overlap import FAMILY


def concentrated(total, count):
    # The first member is the larger byte. Each pair is distinct even
    # after normalisation. The 256 stratum includes (128, 128).
    def regenerate(report):
        shard = report["continuous_shard"]
        rows = history.DiagnosticTests.projected_batch(report)
        for offset, row in enumerate(r for split in rows.values() for r in split):
            index = 100 * shard + offset
            row["key"] = (FAMILY + (255 - index, total - 255 + index)
                          if index < count else ("control", index))
        return rows
    return regenerate


class DistributionTests(unittest.TestCase):
    def test_stratum_shortage_hidden_by_global_capacity(self):
        fixture = history.DiagnosticTests()
        fixture.setUp()
        self.addCleanup(fixture.tearDown)
        fixture.wrong_anchor()
        for total in (255, 256):
            for used in (122, 123, 128):
                with self.subTest(total=total, used=used):
                    data = fixture.exposure(concentrated(total, used))
                    global_count = data["carry_capacity_known_lineage_all_splits"]
                    self.assertEqual(global_count["remaining"], 32896 - used)
                    self.assertFalse(data["independent_root_matched"])
                    self.assertFalse(data["evaluation_admitted"])
                    detail = data["carry_quota_known_lineage_all_splits"]
                    self.assertEqual(detail["canonical_distinct"], used)
                    self.assertEqual(detail["strata"][f"eq{total}"]["canonical_remaining"],
                                     128 - used)
                    self.assertEqual(detail["hypothetical_capacity"], used <= 122)
                    self.assertFalse(detail["evaluation_admitted"] or detail["training"]
                                     or detail["promoted"] or detail["model_evaluated"])


def enumerate_reference(pairs):
    """Use ordered tuples for the old rule and unordered sets for the new."""
    ordered = set(pairs)
    covered = {frozenset(pair) for pair in pairs}
    groups = {name: [0, 0, 0, 0] for name in ("lt255", "eq255", "eq256", "gt256")}
    for b in range(256):
        for a in range(b + 1):
            total = a + b
            name = {255: "eq255", 256: "eq256"}.get(total, "lt255" if total < 255 else "gt256")
            counters = groups[name]
            exact_free = (a, b) not in ordered
            fresh = frozenset((a, b)) not in covered
            counters[0] += 1
            counters[1] += exact_free
            counters[2] += fresh
            counters[3] += exact_free and not fresh
    return groups


class CounterTests(unittest.TestCase):
    def check_counts(self, pairs):
        result = capacity(FAMILY + pair for pair in pairs)
        self.assertEqual(result["ordered_distinct"], len(set(pairs)))
        self.assertEqual(result["canonical_distinct"], len(set(map(frozenset, pairs))))
        self.assertEqual(result["carry_rows"], len(pairs))
        for band, counts in enumerate_reference(pairs).items():
            data = result["strata"][band]
            self.assertEqual([data[key] for key in ("universe", "ordered_remaining",
                                                    "canonical_remaining", "false_novelty")], counts)

    def test_all_ordered_pairs(self):
        self.check_counts([(a, b) for a in range(256) for b in range(256)])

    def test_descending_triangle(self):
        self.check_counts([(b, a) for a in range(256) for b in range(a, 256)])

    def test_late_reverse_and_duplicates(self):
        rng = random.Random(113)
        pairs = [(rng.randrange(256), rng.randrange(256)) for _ in range(8192)]
        pairs += [(b, a) for a, b in pairs[::3]] + pairs[::5]
        self.check_counts(pairs)
        self.check_counts(pairs[::-1])

    def test_invalid_key_cannot_alias_a_marked_slot(self):
        for item in ((True, 0), (1, 0.0), (-1, 0), (0, 256)):
            with self.assertRaises(ValueError):
                capacity([FAMILY + (1, 0), FAMILY + item])

    def test_single_pass_and_fresh_call(self):
        rows = [FAMILY + (1, 0), None, ("m68k", "sub.b-c", 1, 0), FAMILY + (0, 1)]
        out = capacity(iter(rows))
        self.assertEqual((out["rows"], out["unknown"], out["carry_rows"]), (4, 1, 2))
        self.assertEqual(out["status"], "unknown_projection_blocks_qualification")
        self.assertEqual(out["false_novelty"], 0)
        self.assertEqual(capacity([])["canonical_distinct"], 0)
