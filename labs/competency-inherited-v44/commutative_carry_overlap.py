"""Experimental, conservative ADD.B carry-only operand equivalence.

Preserves all other existing projection keys. Canonicalizing a carry-only
query is NOT valid for ADD.B queries returning the full destination, for
SUB.B borrow, or for flags whose semantics depend on operand order.
No admission decision or model inference.
"""
from collections import Counter

FAMILY = ("m68k", "add.b-c")


def canonical(key):
    if key is None:
        return None
    if not isinstance(key, tuple):
        raise ValueError("invalid projection")
    if key[:2] != FAMILY:
        return key
    if len(key) != 4 or any(type(v) is not int or not 0 <= v < 256 for v in key[2:]):
        raise ValueError("invalid ADD.B carry projection")
    a, b = key[2:]
    return FAMILY + (min(a, b), max(a, b))


def compare(source, target):
    """Same ordered projections and target denominator in both methods.

    None means unknown, never a proof of novelty. Values are counts only.
    The new equivalence is deliberately confined to ADD.B carry.
    """
    s = list(source)
    t = list(target)
    source_c = [canonical(k) for k in s]
    target_c = [canonical(k) for k in t]
    ordered = {k for k in s if k is not None}
    unordered = {k for k in source_c if k is not None}
    extra = Counter()
    baseline = candidate = 0
    for raw, norm in zip(t, target_c):
        if raw is None:
            continue
        a, b = raw in ordered, norm in unordered
        if a and not b:
            raise AssertionError("canonicalization lost an overlap")
        baseline += a
        candidate += b
        if b and not a:
            extra[raw[1]] += 1
    return dict(source_rows=len(s), target_rows=len(t),
                source_unknown=s.count(None), target_unknown=t.count(None),
                ordered_hits=baseline, commutative_hits=candidate,
                additional_hits=candidate-baseline,
                additional_by_family=dict(extra))


def carry_capacity(source):
    """Remaining unordered ADD.B input pairs before other exclusions."""
    keys = {canonical(k) for k in source if k is not None and k[:2] == FAMILY}
    total = 256 * 257 // 2
    return dict(universe=total, covered=len(keys), remaining=total-len(keys))
