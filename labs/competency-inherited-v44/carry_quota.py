"""Experimental aggregate capacity diagnostic; not an evaluation selector.

Scope: only ADD.B D1,D0 queries returning C, low-byte operands. Never emits
operands, prompts, seeds, or a holdout. Unknown projections are not proof of
non-overlap. This does not certify ancestry or change any admission policy.
"""
from collections import Counter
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
    ordered, normalized = set(), set()
    rows = unknown = relevant = 0
    for key in source:
        rows += 1
        norm = canonical(key)
        if norm is None:
            unknown += 1
        elif norm[:2] == FAMILY:
            relevant += 1
            ordered.add(key[2:])
            normalized.add(norm[2:])
    counts = {s: Counter(universe=0, ordered_remaining=0,
                         canonical_remaining=0, false_novelty=0)
              for s in STRATA}
    for a in range(256):
        for b in range(a, 256):
            c = counts[stratum(a, b)]
            c["universe"] += 1
            before, after = (a,b) not in ordered, (a,b) not in normalized
            if after and not before:
                raise AssertionError("exclusion weakened")
            c["ordered_remaining"] += before
            c["canonical_remaining"] += after
            c["false_novelty"] += before and not after
    by = {s: dict(counts[s]) for s in STRATA}
    feasible = all(c["canonical_remaining"] >= quota for c in by.values())
    return dict(rows=rows, unknown=unknown, carry_rows=relevant,
                ordered_distinct=len(ordered), canonical_distinct=len(normalized),
                quota=quota, strata=by,
                false_novelty=sum(c["false_novelty"] for c in by.values()),
                hypothetical_capacity=feasible,
                status=("unknown_projection_blocks_qualification" if unknown else
                        "known_capacity_only" if feasible else "insufficient_capacity"),
                evaluation_admitted=False, model_evaluated=False,
                training=False, promoted=False)
