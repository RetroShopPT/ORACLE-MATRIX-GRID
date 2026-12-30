"""Diagnostic-only composition tests with synthetic data."""
import unittest
from unittest.mock import patch

import bench_joint_rows as bench
from carry_sources import EXTERNAL, audit_sources, checked_snapshot
from legacy_rows import checked_joint_snapshot as check


class JointRows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.args = bench.fixture()

    def test_same_rejections(self):
        for fn in (bench.separate, check):
            self.assertEqual(bench.score(fn, self.args), dict(m68k=30, arm64=30, legacy=96))

    def test_one_projection_pass(self):
        for fn, count in ((bench.separate, 2), (check, 1)):
            with patch("practice_rows.checked_snapshot", wraps=checked_snapshot) as practice, \
                 patch("legacy_rows.checked_snapshot", wraps=checked_snapshot) as legacy:
                result = fn(*self.args)
                self.assertEqual(practice.call_count + legacy.call_count, count)
                self.assertEqual(len(result["practice"]), 60)
                self.assertEqual(len(result["legacy"]), 96)

    def test_immutable_keys_used_for_both_checks(self):
        args = bench.fixture(10)
        before = bench.separate(*args)

        def copy_then_mutate(streams, pins):
            copy = checked_snapshot(streams, pins)
            for name in EXTERNAL:
                streams[name].clear()
            return copy

        with patch("practice_rows.checked_snapshot", side_effect=copy_then_mutate):
            self.assertEqual(check(*args), before)
        self.assertTrue(all(not v for v in args[-2].values()))

    def test_all_three_raw_digests_are_required(self):
        packs, digests, raw, expected, streams, pins = self.args
        for domain in packs:
            with self.assertRaisesRegex(ValueError, "practice file mismatch"):
                check({**packs, domain: packs[domain]+b" "}, digests, raw, expected, streams, pins)
        with self.assertRaisesRegex(ValueError, "invalid legacy input or digest"):
            check(packs, digests, raw[:-1], expected, streams, pins)

    def test_no_unpinned_origin(self):
        for name in EXTERNAL:
            pins = self.args[-1].copy()
            pins[name] = (pins[name][0], "0"*64)
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "digest mismatch"):
                check(*self.args[:-1], pins)

    def test_validly_pinned_keys_must_match_raw(self):
        for name in ("practice", "legacy"):
            *raw, streams, pins = self.args
            swapped = dict(streams, **{name: streams[name][::-1]})
            digest = bench.practice.digest(bench.practice.encode([name, swapped[name]]))
            changed = dict(pins, **{name: (len(swapped[name]), digest)})
            with self.assertRaisesRegex(ValueError, name+" projection mismatch"):
                check(*raw, swapped, changed)

    def test_same_exposure_no_admission(self):
        args = bench.fixture(1024)
        report = audit_sources([], check(*args))
        self.assertEqual(report, audit_sources([], bench.separate(*args)))
        self.assertEqual(report["by_source"]["earlier"]["carry_rows"], 1024)
        for key in ("training", "model_evaluated", "promoted", "provenance_verified",
                    "evaluation_admitted"):
            self.assertFalse(report[key])
