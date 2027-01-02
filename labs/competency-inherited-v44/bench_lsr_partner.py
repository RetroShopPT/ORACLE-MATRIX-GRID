"""Compare both bounds on the same exhaustive groups, including the first discrepancy."""
from bench_lsr_pair_delta import oracle
from lsr_pair_delta import _interval
from lsr_partner import _refine


def compare(before=_interval, after=_refine):
    result = dict.fromkeys(("groups", "exact_old", "exact_new", "signed_old",
                            "signed_new", "unsafe", "wider", "narrower"), 0)
    first = None
    for order in (range(8), (0,2,1,4,3,6,5,7), (0,2,4,6,1,3,5,7)):
        for scores, lo, hi in oracle(order, 2):
            a, b = before(order, 2, scores)
            x, y = after(order, 2, scores)
            result["groups"] += 1
            result["exact_old"] += (a, b) == (lo, hi)
            result["exact_new"] += (x, y) == (lo, hi)
            result["signed_old"] += a > 0 or b < 0
            result["signed_new"] += x > 0 or y < 0
            result["unsafe"] += x > lo or y < hi
            result["wider"] += x < a or y > b
            result["narrower"] += y - x < b - a
            if first is None and (x, y) != (a, b):
                first = tuple(order), scores, (a, b), (x, y), (lo, hi)
    return result, first


def full_scale(before=_interval, after=_refine):
    """Simulated sparse, mixed and homogeneous blocks. No model data."""
    import random
    rng = random.Random(971)
    out = dict(groups=0, narrower=0, unsafe=0, wider=0)
    for trial in range(60):
        order = rng.sample(range(600), 600)
        states = {}
        scores = []
        for i in range(0, 600, 20):
            palette = rng.choice(((0,0,0,1), (0,0,0,2), (0,1,2,3), (3,), (0,), (0,3)))
            s = rng.choices(palette, k=20)
            states.update(zip(order[i:i+20], s))
            b, c, d = (s.count(k) for k in (1, 2, 3))
            scores.append(dict(total=20, baseline=b+d, candidate=c+d, gains=c,
                               regressions=b, exact_before=0, exact_after=0))
        def hits(mask):
            return sum(bool(states[x] & mask and states[x+1] & mask) for x in range(0,600,2))
        real = hits(2) - hits(1)
        a, b = before(order, 20, scores)
        x, y = after(order, 20, scores)
        out["groups"] += 1
        out["unsafe"] += not x <= real <= y
        out["wider"] += x < a or y > b
        out["narrower"] += y - x < b - a
    return out


if __name__ == "__main__":
    print(compare())
    print(full_scale())
