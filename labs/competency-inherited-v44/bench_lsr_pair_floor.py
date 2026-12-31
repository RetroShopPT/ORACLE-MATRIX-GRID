"""Small exhaustive ground truth, without model outputs."""
from itertools import product


def oracle(order, width):
    by_counts = {}
    for mask in product((0, 1), repeat=len(order)):
        counts = tuple(sum(mask[i:i+width]) for i in range(0, len(order), width))
        hits = {operand for operand, bit in zip(order, mask) if bit}
        complete = sum(x % 2 == 0 and x+1 in hits for x in hits)
        by_counts[counts] = min(complete, by_counts.get(counts, len(order)))
    return by_counts


def benchmark(fn):
    checked = exact = unsafe = 0
    for order in (list(range(8)), [0,2,4,6,1,3,5,7], [0,1,2,4,3,6,5,7]):
        for counts, expected in oracle(order, 2).items():
            predicted = fn(order, 2, counts)
            checked += 1
            exact += predicted == expected
            unsafe += predicted > expected
    return checked, exact, unsafe


def pooled(order, width, counts):
    return max(0, sum(counts) - len(order)//2)


if __name__ == "__main__":
    from lsr_pair_floor import _minimum
    for func in (pooled, _minimum):
        print(func.__name__, benchmark(func))
