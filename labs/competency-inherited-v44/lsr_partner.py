"""Refine the LSR delta interval using possible outcomes of each partner."""
from functools import lru_cache
import json

from lsr_pair_delta import _interval
from lsr_pairs import require
from lsr_receipts import verify


def _change(a, b):
    # Bits 0 and 1 mark baseline and candidate success, respectively.
    return int(bool(a & b & 2)) - (a & b & 1)


def _local(histogram, internal, external, *, weight_fixed=False):
    """Extrema for one block, relaxing only the external partner counts."""
    def take(left):
        for state, count in enumerate(left):
            if count:
                yield state, left[:state] + (count - 1,) + left[state+1:]

    @lru_cache(None)
    def visit(left):
        remaining = sum(left)
        if not remaining:
            return 0, 0
        low, high = 100, -100
        for a, rest in take(left):
            if remaining > len(external):
                # Spend two local rows and count the edge at both ends.
                for b, tail in take(rest):
                    x, y = visit(tail)
                    cost = 2 * _change(a, b)
                    low, high = min(low, x + cost), max(high, y + cost)
            else:
                x, y = visit(rest)
                choices = external[remaining - 1]
                weight = 2 if weight_fixed and len(choices) == 1 else 1
                costs = [weight * _change(a, b) for b in choices]
                low, high = min(low, x + min(costs)), max(high, y + max(costs))
        return low, high

    require(sum(histogram) == 2 * internal + len(external))
    result = visit(histogram)
    visit.cache_clear()
    return result


def _refine(order, width, scores, *, assign_fixed=False):
    require(type(width) is int and 1 <= width <= 20)
    low, high = _interval(order, width, scores)
    if low == high:
        return low, high
    owner = {x: i // width for i, x in enumerate(order)}
    hist = [(width - s["baseline"] - s["gains"], s["regressions"],
             s["gains"], s["baseline"] - s["regressions"]) for s in scores]
    support = [tuple(j for j, count in enumerate(h) if count) for h in hist]
    lower = upper = 0
    for i, h in enumerate(hist):
        partners = [owner[x ^ 1] for x in order[i*width:(i+1)*width]]
        external = [support[j] for j in partners if j != i]
        if assign_fixed and len(support[i]) == 1:
            # Drop the mixed edges here. Their mixed endpoint pays both shares.
            # Each fixed-fixed edge still contributes once per endpoint.
            state, = support[i]
            a = b = sum(_change(state, support[j][0]) for j in partners
                        if len(support[j]) == 1)
        else:
            a, b = _local(h, partners.count(i) // 2, external,
                          weight_fixed=assign_fixed)
        lower += a
        upper += b
    # Every feasible global assignment contributes exactly twice its delta.
    lo, hi = max(low, -(-lower // 2)), min(high, upper // 2)
    require(lo <= hi)
    return lo, hi


def partner_delta(xs, spec, receipts, *, pins, anchor, plan_hash, batch):
    """Read-only. Suppress every partial result, even if a sign seems certain."""
    order, data = tuple(xs), tuple(receipts)
    state = verify(order, spec, data, pins=tuple(pins), anchor=anchor,
                   plan_hash=plan_hash, batch=batch)
    if state["score"] is None:
        return None
    scores = [json.loads(b.decode("utf-8-sig"))["record"]["score"] for b in data]
    return _refine(order, spec["width"], scores, assign_fixed=True)
