"""Read-only, conservative grouping for paired SWAP register evaluations."""
from collections import Counter
from v45_semantic_audit import MASK, PREFIX, execution, keys


def swap(x):
    if type(x) is not int or not 0 <= x <= MASK:
        raise ValueError("expected uint32")
    return ((x & 65535) << 16) | (x >> 16)


def orbit(x):
    return min(x, swap(x))


def audit_swap(direct, split, sources):
    """Compare two ordered input lists against validated V45 rows in one pass.

    Menus are counted separately: visible w0, but no numeric answer.
    A positive match is a reason to review, never a claim of memorization.
    """
    a, b = tuple(direct), tuple(split)
    if not a or not sources:
        raise ValueError("missing evaluation or sources")
    ids = [orbit(x) for x in a]
    if [orbit(x) for x in b] != ids or b != a:
        raise ValueError("unpaired evaluation")
    if len(set(ids)) != len(a) or any(x == swap(x) for x in a):
        raise ValueError("duplicate, reciprocal or fixed point")
    if any(execution("SWAP D0", x, 0)[1] != swap(x) for x in a):
        raise ValueError("reference mismatch")

    targets = dict(zip(ids, a))
    counts = {}
    exposed = set()
    for name, rows in sources.items():
        stats = Counter()
        for row in rows:
            family, (op, _), _ = keys(row)
            stats["rows"] += 1
            if op != "SWAP D0":
                continue
            stats[family] += 1
            x = int(PREFIX.fullmatch(row["prompt"])[2])
            k = orbit(x)
            if k in targets:
                exposed.add(k)
                direction = "direct" if x == targets[k] else "reverse"
                stats[family + "_" + direction] += 1
        if not stats["rows"]:
            raise ValueError("empty source")
        counts[name] = dict(stats)
    return dict(pairs=len(a), flagged_pairs=len(exposed), sources=counts)
