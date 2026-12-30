"""One fixed chain, five external origins and synthetic corruption controls."""
import hashlib
import json
from statistics import median
from time import perf_counter_ns

import bench_carry_sources as bench
from commutative_carry_overlap import FAMILY
from diagnostic_exposure import diagnose_exposure


def cases():
    for total in (255, 256):
        for name in bench.NAMES:
            clean = bench.sources(total, name, False)
            known = FAMILY + (total - 255, 255)
            clean[name].append(known)
            fresh = clean[name][0]
            # Independent reference, fixed before changing any rows.
            pins = {k: (len(v), hashlib.sha256(json.dumps(
                [k, v], separators=(",", ":"), ensure_ascii=True).encode("ascii")).hexdigest())
                    for k, v in clean.items()}
            for fault, rows in (
                ("intact", [fresh, known]),
                ("empty", []),
                ("truncated", [known]),
                ("replay", [known, known]),
                ("replaced", [FAMILY + (4, 9), known]),
                ("reversed", [FAMILY + fresh[:1:-1], known]),
            ):
                yield total, fault, dict(clean, **{name: rows}), pins


def baseline(args, extra, pins):
    return diagnose_exposure(*args, additional_sources=extra)


def candidate(args, extra, pins):
    from diagnostic_exposure import diagnose_pinned_exposure
    return diagnose_pinned_exposure(*args, additional_sources=extra, expected=pins)


def score(fn, fixture):
    blocked = controls = false_capacity = 0
    inputs = {n: bench.fixture_args(fixture, n) for n in (255, 256)}
    for total, fault, extra, pins in cases():
        try:
            result = fn(inputs[total], extra, pins)
        except ValueError:
            if fault == "intact":
                raise
            blocked += 1
            continue
        union = result["carry_sources"]["union"]
        remaining = union["strata"][f"eq{total}"]["canonical_remaining"]
        if fault == "intact":
            controls += remaining == 5 and not union["hypothetical_capacity"]
        else:
            false_capacity += union["hypothetical_capacity"]
    return dict(blocked=blocked, controls=controls, false_capacity=false_capacity)


def paired(fixture):
    total, _, extra, pins = next(cases())
    args = bench.fixture_args(fixture, total)
    times = [[], []]
    for i in range(102):
        for j in (i % 2, 1 - i % 2):
            start = perf_counter_ns()
            result = (baseline, candidate)[j](args, extra, pins)
            elapsed = (perf_counter_ns() - start) / 1e6
            if result["carry_sources"]["union"]["hypothetical_capacity"]:
                raise AssertionError("incorrect control")
            if i >= 2:
                times[j].append(elapsed)
    return [dict(p50_ms=median(t), p95_ms=sorted(t)[94], p99_ms=sorted(t)[98])
            for t in times]


if __name__ == "__main__":
    fixture = bench.DiagnosticTests()
    fixture.setUp()
    try:
        fixture.wrong_anchor()
        print(json.dumps(dict(baseline=score(baseline, fixture),
                              candidate=score(candidate, fixture), cost=paired(fixture))))
    finally:
        fixture.tearDown()
