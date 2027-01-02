"""Refine completed LSR pairs with the complementary both-wrong count."""
import json

from lsr_pairs import require
from lsr_partner import _refine
from lsr_receipts import verify


def _intersect(order, width, scores):
    """The same paired observations, viewed as hits and then as misses."""
    lo, hi = _refine(order, width, scores, assign_fixed=True)
    if lo == hi:
        return lo, hi
    # In a pair with h hits, both-correct minus both-wrong equals h - 1.
    # A regression in hits is a gain in misses. Formatting is not scored here.
    change = sum(s["candidate"] - s["baseline"] for s in scores)
    misses = [dict(total=width, baseline=width - s["baseline"],
                   candidate=width - s["candidate"], gains=s["regressions"],
                   regressions=s["gains"], exact_before=0, exact_after=0)
              for s in scores]
    a, b = _refine(order, width, misses, assign_fixed=True)
    lower, upper = max(lo, change + a), min(hi, change + b)
    require(lower <= upper)
    return lower, upper


def complement_delta(xs, spec, receipts, *, pins, anchor, plan_hash, batch):
    """Keep the original receipt checks and suppress every partial score."""
    order, data = tuple(xs), tuple(receipts)
    state = verify(order, spec, data, pins=tuple(pins), anchor=anchor,
                   plan_hash=plan_hash, batch=batch)
    if state["score"] is None:
        return None
    scores = [json.loads(b.decode("utf-8-sig"))["record"]["score"] for b in data]
    return _intersect(order, spec["width"], scores)
