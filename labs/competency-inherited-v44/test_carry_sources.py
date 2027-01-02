"""Cross-source exposure is a diagnostic only, never training evidence."""
import json
import unittest

import bench_carry_sources as bench
from carry_sources import EXTERNAL, audit_sources
from commutative_carry_overlap import FAMILY
from diagnostic_exposure import diagnose_exposure
from test_carry_distribution import enumerate_reference


def empty():
    return {name: [] for name in EXTERNAL}


class SourceTests(unittest.TestCase):
    def fixture(self):
        fixture = bench.DiagnosticTests()
        fixture.setUp()
        self.addCleanup(fixture.tearDown)
        fixture.wrong_anchor()
        return fixture

    def test_paired_boundaries(self):
        fixture = self.fixture()
        self.assertEqual(bench.score(bench.baseline, fixture), dict(shortages=0, controls=10))
        self.assertEqual(bench.score(bench.candidate, fixture), dict(shortages=10, controls=10))

    def test_original_diagnostic_and_refusal_unchanged(self):
        args = bench.fixture_args(self.fixture(), 255)
        before = diagnose_exposure(*args)
        after = diagnose_exposure(*args, additional_sources=bench.sources(255, "practice", False))
        detail = after.pop("carry_sources")
        self.assertEqual(after, before)
        self.assertFalse(after["independent_root_matched"])
        self.assertFalse(after["evaluation_admitted"])
        self.assertEqual(detail["external_only"], 1)
        for key in ("training", "model_evaluated", "promoted", "provenance_verified",
                    "evaluation_admitted"):
            self.assertIs(detail[key], False)

    def test_all_ordered_pairs_six_origins(self):
        pairs = [(a, b) for a in range(256) for b in range(256)]
        names = ("lineage",) + EXTERNAL
        chunks = {n: pairs[i::6] for i, n in enumerate(names)}
        rows = {n: [FAMILY + p for p in chunk] for n, chunk in chunks.items()}
        result = audit_sources(iter(rows.pop("lineage")), rows)
        known = set(map(frozenset, chunks["lineage"]))
        for name, chunk in chunks.items():
            unique = set(map(frozenset, chunk))
            part = result["by_source"][name]
            self.assertEqual(part["distinct"], len(unique))
            self.assertEqual(part["also_in_lineage"],
                             0 if name == "lineage" else len(unique & known))
        union = result["union"]
        self.assertEqual(union["ordered_distinct"], 65536)
        self.assertEqual(union["canonical_distinct"], 32896)
        self.assertEqual(result["external_only"], 32896 - len(known))
        for band, counts in enumerate_reference(pairs).items():
            self.assertEqual([union["strata"][band][k] for k in (
                "universe", "ordered_remaining", "canonical_remaining", "false_novelty")], counts)

    def test_replays_across_sources_and_diagonal(self):
        extra = empty()
        extra["legacy"] = [FAMILY + (128, 128)] * 4 + [FAMILY + (2, 1)]
        extra["practice"] = [FAMILY + (128, 128), FAMILY + (1, 2)] * 2
        report = audit_sources([FAMILY + (2, 1)], extra)
        self.assertEqual(report["external_only"], 1)
        self.assertEqual(report["union"]["ordered_distinct"], 3)
        self.assertEqual(report["union"]["canonical_distinct"], 2)
        for name in ("practice", "legacy"):
            self.assertEqual(report["by_source"][name]["also_in_lineage"], 1)
        self.assertEqual(audit_sources([], empty())["union"]["canonical_distinct"], 0)

    def test_unknown_and_irrelevant(self):
        extra = empty()
        extra["regression"] = [None, ("m68k", "sub.b-c", 4, 5),
                               ("arm64", "carry16-in1", 1, 2), ("control", "sentinel")]
        report = audit_sources([None], extra)
        self.assertNotIn("sentinel", json.dumps(report))
        self.assertFalse(report["all_projections_known"])
        self.assertEqual(report["by_source"]["regression"]["unknown"], 1)
        self.assertEqual(report["union"]["unknown"], 2)
        self.assertEqual(report["union"]["carry_rows"], 0)
        self.assertEqual(report["union"]["status"], "unknown_projection_blocks_qualification")

    def test_missing_source_not_empty(self):
        for invalid in (None, {}, dict(empty(), practice=None), dict(empty(), unlisted=[]),
                        dict(empty(), legacy="")):
            with self.assertRaises(ValueError):
                audit_sources([], invalid)

    def test_invalid_key(self):
        for bad in ((), ("m68k",), "bad", FAMILY, FAMILY + (0, 0, 0),
                    FAMILY + (True, 1), FAMILY + (1, 0.0), FAMILY + (-1, 0), FAMILY + (0, 256)):
            with self.assertRaises(ValueError):
                audit_sources([], dict(empty(), generated=[bad]))
