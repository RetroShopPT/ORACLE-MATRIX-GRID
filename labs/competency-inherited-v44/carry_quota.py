"""Experimental aggregate capacity diagnostic; not an evaluation selector.

Scope: only ADD.B D1,D0 queries returning C, low-byte operands. Never emits
operands, prompts, seeds, or a holdout. Unknown projections are not proof of
non-overlap. This does not certify ancestry or change any admission policy.
"""
from commutative_carry_overlap import FAMILY, canonical

STRATA = ("lt255", "eq255", "eq256", "gt256")

def stratum(a, b):
    total = a + b
    if total < 255:
        return STRATA[0]
    if total == 255:
        return STRATA[1]
    if total == 256:
        return STRATA[2]
    return STRATA[3]

def capacity(source, quota=6):
    """Compare ordered vs commutative exclusions on the SAME unordered pool.

    All 32,896 representatives have a <= b. A prior (b,a) is a collision
    even when (a,b) was absent. Six cases per stratum is a *diagnostic*
    proposed quota, not an active benchmark or an admission policy.
    """
    if type(quota) is not int or quota <= 0:
        raise ValueError("invalid stratum quota")
    # For sum t <= 255, floor(t/2)+1 pairs have a <= b. Thus
    # sums 0..254 cover 128**2 pairs. Sums 255 and 256 have 128
    # each. Complementing both bytes maps sum 256 to 254.
    sizes = (128**2, 128, 128, 128**2 - 128)
    by = {s: dict(universe=n, ordered_remaining=n, canonical_remaining=n)
          for s, n in zip(STRATA, sizes)}
    # Row b contains pairs (0,b) through (b,b). Store four pairs
    # per byte with one bit per orientation. Allocate only on first use.
    triangle = None
    rows = unknown = relevant = ordered = normalized = 0
    for key in source:
        rows += 1
        norm = canonical(key)
        if norm is None:
            unknown += 1
            continue
        if norm[:2] != FAMILY:
            continue
        relevant += 1
        a, b = norm[2:]
        if triangle is None:
            triangle = bytearray(sum(sizes) // 4)
        slot = b * (b + 1) // 2 + a
        byte = slot >> 2
        shift = (slot & 3) * 2
        flag = 1 if key[2] == a else 2
        seen = (triangle[byte] >> shift) & 3
        if seen & flag:
            continue
        triangle[byte] |= flag << shift
        ordered += 1
        counts = by[stratum(a, b)]
        if not seen:
            normalized += 1
            counts["canonical_remaining"] -= 1
        if flag == 1:
            counts["ordered_remaining"] -= 1
    for counts in by.values():
        counts["false_novelty"] = counts["ordered_remaining"] - counts["canonical_remaining"]
    feasible = all(c["canonical_remaining"] >= quota for c in by.values())
    return dict(rows=rows, unknown=unknown, carry_rows=relevant,
                ordered_distinct=ordered, canonical_distinct=normalized,
                quota=quota, strata=by,
                false_novelty=sum(c["false_novelty"] for c in by.values()),
                hypothetical_capacity=feasible,
                status=("unknown_projection_blocks_qualification" if unknown else
                        "known_capacity_only" if feasible else "insufficient_capacity"),
                evaluation_admitted=False, model_evaluated=False,
                training=False, promoted=False)
