"""Diagnostic only for unsigned v45 MOVE.W D1,D0, flags excluded."""
from collections import Counter


def parts(d0, d1):
    if any(type(x) is not int or not 0 <= x < 2**32 for x in (d0, d1)):
        raise ValueError("two uint32 registers required")
    return d0 >> 16, d1 & 65535


def diagnose(d0, d1, result):
    hi, lo = parts(d0, d1)
    actual_hi, actual_lo = parts(result, result)
    return tuple(name for name, a, b in (
        ("preserve", hi, actual_hi), ("insert", lo, actual_lo)) if a != b)


def screen(source, target):
    """Compare pair overlap with exposure of either component, by role."""
    seen = {parts(x, y) for x, y in source}
    highs = {h for h, _ in seen}
    lows = {l for _, l in seen}
    out = Counter()
    for x, y in target:
        h, l = parts(x, y)
        if (h, l) in seen:
            out["pair"] += 1
        elif h in highs and l in lows:
            out["recombined"] += 1
        elif h in highs:
            out["preserve"] += 1
        elif l in lows:
            out["insert"] += 1
        else:
            out["neither"] += 1
    return dict(out)


def measure(rows):
    """Consume the exact ordered output of move_word_refs.cpp."""
    clean = hits = localized = 0
    for i, (x, y, reg, ccr) in zip(range(65536), rows, strict=True):
        low = (257*i + 19) % 65536
        if x != i*65536 + (i ^ 0x55aa) or y != (i ^ 0x1234)*65536 + low:
            raise ValueError("input drift")
        ref = i*65536 + low
        if ccr != (i & 16) + (8 if low >= 32768 else 4 if not low else 0):
            raise ValueError("unexpected reference CCR")
        if ref != reg or diagnose(x, y, reg):
            raise ValueError("result drift")
        clean += 1
        for mask, label in ((65536, ("preserve",)), (1, ("insert",)),
                            (65537, ("preserve", "insert"))):
            value = reg ^ mask
            hits += int(ref != value)
            localized += int(diagnose(x, y, value) == label)
    return dict(clean=clean, exact_detected=hits, localized=localized)


def panel(excluded, count=6):
    """Fixed diagnostic quartets. Exclude both effective halves by role.

    Each quartet changes the preserved and inserted sign bits independently.
    Never silently reduce count. These are grouped tool checks, not training data.
    """
    if type(count) is not int or not 1 <= count <= 64:
        raise ValueError("invalid quartet count")
    blocked = {parts(x, y) for x, y in excluded}
    highs = {hi % 32768 for hi, _ in blocked}
    lows = {lo % 32768 for _, lo in blocked}
    groups = []
    for i in range(32768):
        hi, lo = (8191*i + 109) % 32768, (257*i + 19) % 32768
        if hi in highs or lo in lows:
            continue
        groups.append(tuple(((hi + a) * 65536 + 0x55aa, 0xabcd0000 + lo + b)
                            for a in (0, 32768) for b in (0, 32768)))
        if len(groups) == count:
            return tuple(groups)
    raise ValueError("insufficient disjoint sign pairs")


if __name__ == "__main__":
    import sys
    print(measure(tuple(map(int, line.split())) for line in sys.stdin))
