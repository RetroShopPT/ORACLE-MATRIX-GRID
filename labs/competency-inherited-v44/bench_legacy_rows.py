"""Reproducible, synthetic-only comparison. Never prints rows or projections."""
import hashlib
import json
import os
import subprocess
from time import perf_counter_ns

from carry_sources import EXTERNAL, checked_snapshot


def witness(family, cases):
    path = os.environ[f"LEGACY_{family.upper()}_REFERENCE"]
    payload = "".join(" ".join(map(str, args)) + "\n" for args in cases)
    run = subprocess.run([path], input=payload, text=True, capture_output=True,
                         check=True, timeout=5)
    return list(map(int, run.stdout.splitlines()))


def fixture():
    rows, keys = [], []

    def add(family, prompt, answer, *key):
        rows.append(dict(domain="m68k", family=family, prompt="M68K: " + prompt,
                         answer=str(answer)))
        keys.append(("m68k", *key))

    pairs = [(i, s-i) for i in range(1, 17) for s in (65534, 65535)]
    for (a, b), c in zip(pairs, witness("carry", pairs), strict=True):
        add("carry", f"Add low 16 bits of {b + 65536} and {a} with carry-in 1. "
            "Return carry-out.", c, "carry16-in1", a, b)
    fields = [(0xFEDCBA98, 31, i) for i in range(32)]
    for (x, hi, lo), out in zip(fields, witness("field", fields), strict=True):
        add("field", f"Extract bits {hi}..{lo} inclusive of {x} (LSB=0).",
            out, "extract-field-u32", hi, lo, out)
    merges = [(0x89ABCDEF, 0x12345000+i, i % 29) for i in range(32)]
    for (x, b, lo), out in zip(merges, witness("merge", merges), strict=True):
        add("merge", f"Replace bits {lo+3}..{lo} of {x} with low nibble of {b} (LSB=0).",
            out, "replace-nibble-u32", lo, out - (b % 16) * 2**lo, b % 16)
    return rows, keys


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(rows):
    return b"".join(json.dumps(r, separators=(",", ":")).encode("ascii") + b"\n"
                    for r in rows)


def manifest(keys):
    streams = {name: [] for name in EXTERNAL}
    streams["legacy"] = keys
    pins = {k: (len(v), digest(json.dumps([k, v], separators=(",", ":")).encode("ascii")))
            for k, v in streams.items()}
    return streams, pins


def baseline(raw, streams, pins, expected):
    # Stronger control than projections alone. Check the same raw digest too.
    if digest(raw) != expected:
        raise ValueError("digest mismatch")
    return checked_snapshot(streams, pins)


def candidate(*args):
    from legacy_rows import checked_legacy_snapshot
    return checked_legacy_snapshot(*args)


def score(fn, rows, keys):
    streams, pins = manifest(keys)
    raw = encode(rows)
    if fn(raw, streams, pins, digest(raw))["legacy"] != tuple(keys):
        raise AssertionError("control")
    blocked = 0
    for i, original in enumerate(rows):
        bad = rows.copy()
        bad[i] = dict(original, answer=str(int(original["answer"]) ^ 1))
        # Simulate a source already wrong at freeze time, not later corruption.
        frozen = encode(bad)
        try:
            fn(frozen, streams, pins, digest(frozen))
        except ValueError:
            blocked += 1
    return dict(correct_rows=len(rows), single_faults=len(rows), rejected=blocked)


def compare():
    rows, keys = fixture()
    raw = encode(rows)
    args = raw, *manifest(keys), digest(raw)
    methods = (baseline, candidate)
    result = {f.__name__: score(f, rows, keys) for f in methods}
    times = {f: [] for f in methods}
    for i in range(102):
        for f in methods[::1 if i % 2 else -1]:
            start = perf_counter_ns()
            f(*args)
            elapsed = perf_counter_ns() - start
            if i >= 2:
                times[f].append(elapsed)
    for f in methods:
        result[f.__name__]["batch_us"] = {
            f"p{p}": sorted(times[f])[p-1] / 1000 for p in (50, 95, 99)}
    return dict(result, fixture_sha256=digest(raw), pairs=100)


if __name__ == "__main__":
    print(json.dumps(compare()))
