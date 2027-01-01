"""Offline v44 EXT.W diagnostics. Never infer a reason from a final word alone."""
from lineage_panel import require

FIELDS = ("byte", "sign", "signed", "word")


def trace(x):
    require(type(x) is int and 0 <= x < 2**32)
    byte = x & 255
    sign = byte >> 7
    signed = byte - 256 * sign
    return (byte, sign, signed, signed % 65536)


def grade(x, reference, observed):
    """Report exactness separately from the first observed mismatch."""
    expected = trace(x)
    require(type(reference) is int and reference == expected[-1])
    require(type(observed) in (tuple, list) and len(observed) in (1, 4))
    require(all(type(value) is int for value in observed))
    correct = observed[-1] == reference
    if len(observed) == 1:
        return correct, "unobserved"
    return correct, next((name for name, a, b in zip(FIELDS, expected, observed)
                          if a != b), "consistent")


def pairs(blocked):
    """Block both members on any overlap. Do not select using outputs."""
    require(isinstance(blocked, (set, frozenset)) and bool(blocked))
    require(all(type(b) is int and 0 <= b < 256 for b in blocked))
    rows = []
    for b in range(128):
        if b not in blocked and b + 128 not in blocked:
            x = ((0x314159 + b * 65537) << 8) | b
            rows.extend([x, x ^ 128])
    require(bool(rows))
    return rows


def compare(x, reference, observed):
    """Same terminal value in both arms. No generation or correction."""
    require(type(observed) in (tuple, list) and len(observed) == 4)
    direct = grade(x, reference, observed[-1:])
    steps = grade(x, reference, observed)
    return direct, steps
