"""Paired, synthetic ADD.B capacity comparison over the same lineage and sources."""
import json
from statistics import median
from time import perf_counter_ns

from commutative_carry_overlap import FAMILY
from diagnostic_exposure import diagnose_exposure
from lineage import sha
from test_carry_distribution import concentrated
from test_diagnostic_exposure import DiagnosticTests

NAMES = ("practice", "earlier", "regression", "generated", "legacy")


def fixture_args(fixture, total):
    return (fixture.r, fixture.paths[-1].name, sha(fixture.paths[-1] / "report.json"),
            "r", fixture.previous, concentrated(total, 122), lambda row: row["key"])


def sources(total, name, overlap):
    # The next pair at index 122 is absent from the known lineage. Index 0
    # already occurred there in reverse order. No source holds a model output.
    i = 0 if overlap else 122
    key = FAMILY + (total - 255 + i, 255 - i)
    return {s: [key] if s == name else [] for s in NAMES}


def baseline(args, extra):
    return diagnose_exposure(*args)["carry_quota_known_lineage_all_splits"]


def candidate(args, extra):
    return diagnose_exposure(*args, additional_sources=extra)["carry_sources"]["union"]


def score(fn, fixture):
    shortages = controls = 0
    for total in (255, 256):
        args = fixture_args(fixture, total)
        for name in NAMES:
            for overlap in (False, True):
                result = fn(args, sources(total, name, overlap))
                remaining = result["strata"][f"eq{total}"]["canonical_remaining"]
                if overlap:
                    controls += remaining == 6 and result["hypothetical_capacity"]
                else:
                    shortages += remaining == 5 and not result["hypothetical_capacity"]
    return dict(shortages=shortages, controls=controls)


def paired(fixture):
    args = fixture_args(fixture, 256)
    extra = sources(256, "generated", False)
    times = [[], []]
    for i in range(102):
        for j in (i % 2, 1 - i % 2):
            start = perf_counter_ns()
            result = (baseline, candidate)[j](args, extra)
            elapsed = (perf_counter_ns() - start) / 1e6
            if result["strata"]["eq256"]["canonical_remaining"] != 6 - j:
                raise AssertionError("unexpected capacity")
            if i >= 2:
                times[j].append(elapsed)
    return [dict(p50_ms=median(t), p95_ms=sorted(t)[94], p99_ms=sorted(t)[98])
            for t in times]


if __name__ == "__main__":
    fixture = DiagnosticTests()
    fixture.setUp()
    try:
        fixture.wrong_anchor()
        print(json.dumps(dict(baseline=score(baseline, fixture),
                              candidate=score(candidate, fixture), cost=paired(fixture))))
    finally:
        fixture.tearDown()
