"""Small independent exhaustive check. No real examples, scores or weights."""
from collections import defaultdict
from itertools import product


def reference(n, size):
    groups = defaultdict(set)
    for pairs in product(((0, 0), (0, 1), (1, 0), (1, 1)), repeat=n):
        before, after = zip(*pairs)
        losses = sum(a > b for a, b in pairs)
        key = sum(before), sum(after), losses
        groups[key].add(sum(after[:size]) - sum(before[:size]))
    return {k: (min(v), max(v)) for k, v in groups.items()}


def separate(score, size):
    """Treat the two accuracy totals independently of paired regressions."""
    n, b, c = score["total"], score["baseline"], score["candidate"]
    return max(0, c-(n-size))-min(b, size), min(c, size)-max(0, b-(n-size))


def measure(fn):
    checked = loose = unsafe = 0
    for n in range(2, 8):
        for size in range(1, n):
            for (b, c, r), (lo, hi) in reference(n, size).items():
                row = dict(total=n, baseline=b, candidate=c, regressions=r)
                lower, upper = fn(row, size)
                unsafe += lower > lo or upper < hi
                loose += lower < lo or upper > hi
                checked += 1
    return checked, loose, unsafe


if __name__ == "__main__":
    print("separate", measure(separate))
    from execution_bounds import bounds
    print("paired", measure(bounds))
