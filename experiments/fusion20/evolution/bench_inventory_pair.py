"""Offline integer-ms reference with inclusive endpoint uncertainties."""
from itertools import product

from inventory_time import bounds


def cases():
    for gap, d1, d2, e, d in product(range(-6, 7), range(1, 6), range(1, 6),
                                     range(3), range(3)):
        yield ((0, d1), (gap, d2)), e, d


def reference(rows, e, d):
    def ticks(at, size):
        for stop in range(at, at + e + 1):
            for length in range(size, size + d + 1):
                yield set(range(stop - length, stop))
    results = [(len(a | b), len(a & b))
               for a, b in product(*(ticks(*row) for row in rows))]
    return tuple((min(column), max(column)) for column in zip(*results))


def previous(rows, e, d):
    # Centre both ranges exactly at twice the resolution, including odd widths.
    centred = [(2 * end + e, 2 * size + d) for end, size in rows]
    return tuple((lo / 2, hi / 2) for lo, hi in
                 bounds(centred, end_error=e, duration_error=d))


def measure(fn):
    exact = unsafe = total = width = 0
    for rows, e, d in cases():
        target = reference(rows, e, d)
        result = fn(rows, e, d)
        exact += target == result
        unsafe += any(lo > a or hi < b
                      for (lo, hi), (a, b) in zip(result, target))
        width += sum(hi - lo for lo, hi in result)
        total += 1
    return dict(total=total, exact=exact, unsafe=unsafe, width=width)


if __name__ == "__main__":
    print("centred", measure(previous))
    from inventory_pair import pair_bounds
    print("pair", measure(pair_bounds))
