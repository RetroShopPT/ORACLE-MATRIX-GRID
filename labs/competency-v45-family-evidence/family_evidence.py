"""Experimental, aggregate-only competence evidence; never changes acceptance.

Inputs are synthetic or authorized evaluation rows, with aligned boolean flags
from the same frozen split, not model text. No IDs, prompts, or answers returned.
"""
FAMILIES = ("translate", "execute")
FIELDS = ("total", "baseline", "candidate", "exact_before", "exact_after",
          "regressions", "corrections")
MAX_ROWS = 10000


def paired_families(rows, before, after):
    """Report exact per-family aggregate counts from paired existing flags."""
    n = len(rows)
    if not 0 < n <= MAX_ROWS:
        raise ValueError("row budget")
    vectors = []
    for phase in (before, after):
        for key in ("semantic", "exact"):
            v = phase.get(key)
            if not isinstance(v, (tuple, list)) or len(v) != n:
                raise ValueError("flag count")
            if any(type(x) is not bool for x in v):
                raise ValueError("non-boolean flag")
            vectors.append(v)
    b, bx, c, cx = vectors
    seen = set()
    groups = {f: dict.fromkeys(FIELDS, 0) for f in FAMILIES}
    for i, row in enumerate(rows):
        if not isinstance(row, dict):
            raise ValueError("invalid row")
        family, identifier = row.get("family"), row.get("id")
        if family not in FAMILIES or not isinstance(identifier, str) or not identifier or identifier in seen:
            raise ValueError("invalid family or row identity")
        seen.add(identifier)
        if (bx[i] and not b[i]) or (cx[i] and not c[i]):
            raise ValueError("exact without semantic correctness")
        g = groups[family]
        for k, v in zip(FIELDS, (1, b[i], c[i], bx[i], cx[i],
                                 b[i] and not c[i], c[i] and not b[i])):
            g[k] += v
    totals = {k: sum(g[k] for g in groups.values()) for k in FIELDS}
    return {"families": groups, "totals": totals, "scope": "paired_internal_flags",
            "independence_verified": False, "model_weight_gain_verified": False}


def aggregate_bounds(family_counts, score):
    """Sharp feasible bounds when only aggregate counts were retained.

    Four transition classes have counts fixed by total, before/after and
    regressions. A family of size m can contain any m of those transitions.
    The minimum/maximum net gain chooses regressions/corrections first.
    These are marginal bounds, not simultaneous assignments or observed scores.
    """
    if set(family_counts) != set(FAMILIES):
        raise ValueError("family coverage")
    counts = list(family_counts.values())
    if any(type(x) is not int or x < 0 for x in counts):
        raise ValueError("invalid family count")
    n = sum(counts)
    if not 0 < n <= MAX_ROWS:
        raise ValueError("row budget")
    t, b, c, r = (score.get(k) for k in ("total", "baseline", "candidate", "regressions"))
    if any(type(x) is not int for x in (t,b,c,r)) or t != n:
        raise ValueError("invalid aggregate")
    q = c - b + r  # corrected
    stable_correct, stable_wrong = b-r, n-c-r
    if min(q,r,stable_correct,stable_wrong) < 0:
        raise ValueError("infeasible aggregate")

    def interval(m, successes):
        return [max(0,m-(n-successes)), min(m,successes)]

    out = {}
    for family, m in family_counts.items():
        zeros = stable_correct + stable_wrong
        min_gain = -min(m,r) + max(0,m-r-zeros)
        max_gain = min(m,q) - max(0,m-q-zeros)
        out[family] = {"total": m, "baseline_range": interval(m,b),
                       "candidate_range": interval(m,c),
                       "corrections_range": interval(m,q),
                       "regressions_range": interval(m,r),
                       "net_gain_range": [min_gain,max_gain]}
    return {"families": out, "scope": "aggregate_bounds_not_observed",
            "independence_verified": False, "model_weight_gain_verified": False}
