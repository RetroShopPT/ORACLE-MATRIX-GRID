"""Staging only. No I/O, split assignment, training or admission."""
from collections import defaultdict
import hashlib
import json

from legacy_field_projection import expected, parse, projection
from legacy_field_split import diagnostic


# Sweep widths at each depth, alternating low and high offsets.
def _geometries():
    for depth in range(32):
        for width in range(1, 33 - depth):
            lo = depth // 2 if depth % 2 == 0 else 32 - width - depth // 2
            yield lo + width - 1, lo


GEOMETRIES = tuple(_geometries())


def _verified(row):
    key = projection(row)
    if key is None:
        raise ValueError("unverified field")
    return key


def generate(exclusions, seed):
    """Emit one synthetic row per available position and width in memory.

    The first word depends only on the geometry and seed. On collision
    advance the extracted value modulo its width. At most k+1 probes when
    k distinct values are forbidden. Never enumerate the 32-bit universe.
    """
    if type(seed) is not int or not 0 <= seed < 2**32:
        raise ValueError("expected uint32 seed")
    blocked = defaultdict(set)
    for row in exclusions:
        _, _, hi, lo, value = _verified(row)
        blocked[hi, lo].add(value)
    rows = []
    for hi, lo in GEOMETRIES:
        used = blocked[hi, lo]
        size = 1 << (hi - lo + 1)
        if len(used) == size:
            continue
        tag = b"field-u32-v1/" + seed.to_bytes(4, "big") + bytes((hi, lo))
        word = int.from_bytes(hashlib.sha256(tag).digest()[:4], "big")
        mask = size - 1
        value = (word >> lo) & mask
        while value in used:
            value = (value + 1) & mask
        word = (word & ~(mask << lo)) | (value << lo)
        rows.append(dict(domain="m68k", family="field", answer=str(value),
                         prompt=f"M68K: Extract bits {hi}..{lo} inclusive of {word} (LSB=0)."))
    return rows


def _fingerprint(keys):
    return hashlib.sha256(json.dumps(sorted(keys), separators=(",", ":")).encode()).hexdigest()


def measure(reference, candidate, independent):
    """Same verification path for old and synthetic rows. Only aggregates leave."""
    reference, candidate = list(reference), list(candidate)
    if not reference or not candidate:
        raise ValueError("empty bank")
    ref = {_verified(row) for row in reference}
    keys = [_verified(row) for row in candidate]
    cases = [parse(row) for row in reference + candidate]
    observed = list(independent(cases))
    if len(observed) != len(cases):
        raise ValueError("independent result cardinality")
    for index, (case, value) in enumerate(zip(cases, observed)):
        if type(value) is not int or value != expected(*case):
            raise ValueError(f"independent mismatch at row {index}")
    fresh = set(keys) - ref
    geometry = {(hi, lo) for _, _, hi, lo, _ in fresh}
    report = diagnostic(reference, candidate)
    report.update(exclusive_geometries=len(geometry),
                  exclusive_widths=len({hi-lo+1 for hi, lo in geometry}),
                  exclusive_offsets=len({lo for hi, lo in geometry}),
                  reference_keys_sha256=_fingerprint(ref),
                  candidate_keys_sha256=_fingerprint(keys),
                  independent_checked=len(cases), independent_mismatches=0)
    return report


def coverage(reference, seed, independent, *, limit=528):
    """Report the exact feasibility ceiling, even for a fixed-size prefix."""
    reference = list(reference)
    if type(limit) is not int or not 1 <= limit <= len(GEOMETRIES):
        raise ValueError("invalid limit")
    rows = generate(reference, seed)
    selected = rows[:limit]
    report = measure(reference, selected, independent)
    report.update(geometries_total=len(GEOMETRIES), available=len(rows),
                  exhausted=len(GEOMETRIES)-len(rows), requested=limit,
                  shortfall=limit-len(selected), origin="synthetic-field-u32-v1")
    if report["exclusive_geometries"] != len(selected):
        raise ValueError("geometry or exclusion invariant")
    return report
