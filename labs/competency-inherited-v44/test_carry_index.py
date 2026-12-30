"""Synthetic index invariants. No examples from training or evaluation."""
import unittest
from unittest.mock import Mock, patch

import freeze_selection as selector
from test_freeze_carry import CARRY, first, project, question, signature, swapped
from test_prepare_carry import exercise


class BankIndexTests(unittest.TestCase):
    def test_validate_before_deduplication(self):
        for suffix in [(False, 1), (0, 1.0), (-1, 0), (256, 1), (1,), (1, 2, 3)]:
            for legacy in (False, True):
                with self.subTest(suffix=suffix, legacy=legacy):
                    index = selector._BankIndex(Mock(side_effect=[CARRY + (0, 1), CARRY + suffix]))
                    index.add_generated({"prompt": "valid"})
                    with self.assertRaisesRegex(ValueError, "invalid ADD.B"):
                        if legacy:
                            index.add_legacy("bad")
                        else:
                            index.add_generated({"prompt": "bad"})
                    self.assertFalse(index.contains("bad", None))
                    self.assertEqual(index.carry, {CARRY + (0, 1)})

    def test_exact_only_legacy_and_no_unknown_generated(self):
        index = selector._BankIndex(project)
        index.add_legacy("unrecognized")
        self.assertTrue(index.contains("unrecognized", None))
        self.assertFalse(index.contains("other", None))
        with self.assertRaisesRegex(ValueError, "unrecognized generated"):
            index.add_generated({"prompt": "unrecognized"})

    def test_one_validation_per_unique_prompt(self):
        index = selector._BankIndex(project)
        a, b = question(0, 1, 255), question(0, 255, 1)
        with patch.object(selector, "canonical", wraps=selector.canonical) as check:
            index.add_generated(a)
            index.add_generated(a)
            index.add_legacy(a["prompt"])
            index.add_legacy(b["prompt"])
            index.add_legacy(b["prompt"])
            self.assertEqual(check.call_count, 2)
        self.assertEqual(index.generated, {a["prompt"]})
        self.assertEqual(index.legacy, {b["prompt"]})
        self.assertEqual(index.carry, {CARRY + (1, 255)})

    def test_only_carry_can_exclude_by_key_from_bank(self):
        index = selector._BankIndex(project)
        row = question(1, 7, 9)
        index.add_generated(row)
        self.assertTrue(index.contains(row["prompt"], None))
        self.assertIn(project(row), index.generated_keys)
        self.assertFalse(index.contains("different", project(row)))

    def test_bank_bound_to_projector(self):
        old = [(1, i, 50) for i in range(20)]
        with self.assertRaisesRegex(ValueError, "projector mismatch"):
            selector.choose_holdout(question, project, [], [], [],
                                    selector._BankIndex(lambda r: None),
                                    [question(*c) for c in old], old, 3)

    def test_carry_boundaries_both_sources(self):
        for seed, total in [(158, 254), (430, 255), (141, 256), (34, 257)]:
            pair = signature(*first(seed))
            self.assertEqual(sum(pair), total)
            self.assertEqual(signature(*swapped(*first(seed))), pair)
            for legacy in (False, True):
                with self.subTest(total=total, legacy=legacy):
                    out = exercise(size=16, seed=seed, legacy=legacy)
                    self.assertEqual(out["full_v44_exact_rows"], 16)
                    self.assertEqual(out["bank_carry_keys"], 16 + int(legacy))
                    self.assertEqual(out["full_v44_novel_exact_hits"], 0)
                    self.assertEqual(out["full_v44_novel_projected_hits"], 0)
                    fresh = [signature(x, y) for op, x, y in out["novel_cases"] if op == 0]
                    self.assertEqual(len(fresh), 2)
                    self.assertNotIn(pair, fresh)
