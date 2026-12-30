"""Integrity checks for the optional, read-only M68K exposure diagnostic."""
import hashlib
import json
import unittest
from unittest.mock import patch

import bench_pinned_sources as bench
from carry_sources import checked_snapshot
from commutative_carry_overlap import FAMILY
from diagnostic_exposure import diagnose_pinned_exposure


class PinTests(unittest.TestCase):
    def setUp(self):
        self.total, _, self.extra, self.pins = next(bench.cases())

    def fixture(self):
        obj = bench.bench.DiagnosticTests()
        obj.setUp()
        self.addCleanup(obj.tearDown)
        obj.wrong_anchor()
        return obj

    def test_comparison(self):
        fixture = self.fixture()
        self.assertEqual(bench.score(bench.baseline, fixture),
                         dict(blocked=0, controls=10, false_capacity=40))
        self.assertEqual(bench.score(bench.candidate, fixture),
                         dict(blocked=50, controls=10, false_capacity=0))

    def test_no_clearance_or_private_data(self):
        args = bench.bench.fixture_args(self.fixture(), self.total)
        before = bench.baseline(args, self.extra, self.pins)
        pins = json.loads(json.dumps(self.pins))
        after = bench.candidate(args, self.extra, pins)
        sources = after["carry_sources"]
        self.assertIs(sources.pop("external_projection_pins_matched"), True)
        self.assertEqual(before, after)
        self.assertFalse(sources["provenance_verified"])
        self.assertFalse(after["independent_root_matched"])
        self.assertFalse(after["evaluation_admitted"])
        self.assertNotIn(self.pins["practice"][1], json.dumps(after))

    def test_no_fallback_to_unpinned_path(self):
        for bad in (None, {}, dict(self.pins, extra=(0, "x")), dict(self.pins, practice=None)):
            with self.assertRaises(ValueError), patch("diagnostic_exposure.diagnose_exposure") as run:
                diagnose_pinned_exposure(*([None] * 7), additional_sources=self.extra, expected=bad)
            run.assert_not_called()

    def test_mutation_after_check_cannot_change_report(self):
        args = list(bench.bench.fixture_args(self.fixture(), self.total))
        original = args[5]

        def mutate(report):
            self.extra["practice"].clear()
            return original(report)

        args[5] = mutate
        out = bench.candidate(args, self.extra, self.pins)["carry_sources"]
        self.assertEqual(self.extra["practice"], [])
        self.assertEqual(out["by_source"]["practice"]["rows"], 2)
        self.assertEqual(out["union"]["strata"]["eq255"]["canonical_remaining"], 5)

    def test_origin_swap_even_with_corresponding_pins(self):
        def swap(d):
            return dict(d, earlier=d["practice"], practice=d["earlier"])
        with self.assertRaisesRegex(ValueError, "digest"):
            checked_snapshot(swap(self.extra), swap(self.pins))

    def test_reorder_same_pairs_changes_digest(self):
        self.extra["practice"].reverse()
        with self.assertRaisesRegex(ValueError, "digest"):
            checked_snapshot(self.extra, self.pins)

    def test_explicit_empty_is_distinct_from_missing(self):
        checked_snapshot(self.extra, self.pins)
        for name in self.extra:
            partial = self.extra.copy()
            del partial[name]
            with self.assertRaises(ValueError):
                checked_snapshot(partial, self.pins)

    def test_pin_types_and_wrong_digest(self):
        digest = self.pins["earlier"][1]
        for pin in ((False, digest), (0.0, digest), (0, digest.upper()), (0, None),
                    (0, digest, 0), (0, "0" * 64), (0, "")):
            with self.assertRaises(ValueError):
                checked_snapshot(self.extra, dict(self.pins, earlier=pin))

    def test_even_matching_pins_do_not_allow_unknown_or_mutable_keys(self):
        for key in (None, (), FAMILY + (0, True), FAMILY + (256, 0),
                    FAMILY + (4, 1.0), list(FAMILY + (4, 9)), ("other", ["value"])):
            raw = json.dumps(["practice", [key]], separators=(",", ":")).encode()
            pin = (1, hashlib.sha256(raw).hexdigest())
            with self.assertRaises(ValueError):
                checked_snapshot(dict(self.extra, practice=[key]), dict(self.pins, practice=pin))
