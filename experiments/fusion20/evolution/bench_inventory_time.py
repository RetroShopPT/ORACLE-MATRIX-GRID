"""Small exhaustive replay. The reference counts occupied millisecond ticks."""
from itertools import product


def cases():
    spans = [(end, size) for end in range(1, 9) for size in range(1, end + 1)]
    for pair in product(spans, repeat=2):
        ticks = [set(range(end - size, end)) for end, size in pair]
        yield pair, (len(ticks[0] | ticks[1]), len(ticks[0] & ticks[1]))


def additive(pair):
    return sum(size for _, size in pair)


def measure(candidate=None):
    total = additive_exact = union_exact = parallel_exact = 0
    for pair, (union, parallel) in cases():
        total += 1
        additive_exact += additive(pair) == union
        if candidate:
            result = candidate(pair, end_error=0, duration_error=0)
            union_exact += result[0] == (union, union)
            parallel_exact += result[1] == (parallel, parallel)
    return total, additive_exact, union_exact, parallel_exact


if __name__ == "__main__":
    from inventory_time import bounds
    print(measure(bounds))
