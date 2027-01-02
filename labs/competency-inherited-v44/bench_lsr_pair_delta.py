"""Exhaust all four joint outcomes per row. Group by observable summaries."""
from itertools import product
from lsr_pair_floor import _minimum
from lsr_pair_delta import _interval


def oracle(order, width):
    groups = {}
    for states in product(range(4), repeat=len(order)):
        rows = dict(zip(order, states))
        def complete(bit):
            return sum(bool(rows[x] & rows[x + 1] & bit) for x in rows if x % 2 == 0)
        delta = complete(2) - complete(1)
        key = tuple(tuple(states[i:i+width].count(j) for j in range(4))
                    for i in range(0, len(order), width))
        groups.setdefault(key, set()).add(delta)
    for key, values in groups.items():
        scores = [dict(total=width, baseline=b+d, candidate=c+d, gains=c, regressions=b,
                       exact_before=0, exact_after=0) for a,b,c,d in key]
        yield scores, min(values), max(values)


def reference(order, width, scores):
    def bounds(key):
        values = [row[key] for row in scores]
        return _minimum(order, width, values), sum(values) // 2
    b, B = bounds("baseline")
    c, C = bounds("candidate")
    return c - B, C - b


def benchmark():
    result = {k: 0 for k in ("groups", "tighter", "exact_old", "exact_new",
                              "signed_old", "signed_new", "unsafe", "wider")}
    for order in (range(8), (0,2,1,4,3,6,5,7), (0,2,4,6,1,3,5,7)):
        for scores, lo, hi in oracle(order, 2):
            a, b = reference(order, 2, scores)
            x, y = _interval(order, 2, scores)
            result["groups"] += 1
            result["tighter"] += y - x < b - a
            result["exact_old"] += (a, b) == (lo, hi)
            result["exact_new"] += (x, y) == (lo, hi)
            result["signed_old"] += a > 0 or b < 0
            result["signed_new"] += x > 0 or y < 0
            result["unsafe"] += x > lo or y < hi
            result["wider"] += x < a or y > b
    return result


if __name__ == "__main__":
    print(benchmark())
