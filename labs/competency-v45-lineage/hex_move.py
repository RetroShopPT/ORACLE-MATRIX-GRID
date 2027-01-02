"""Diagnostic on the fixed MOVE.W quartets, with separate no-change controls."""
from move_word import parts
from paired_move import prompts, unsigned


def paired_inputs(x, y):
    plain = prompts(x, y)[0]
    fixed = plain.replace(f"w0={x}, w1={y}", f"w0=0x{x:08X}, w1=0x{y:08X}")
    if fixed == plain:
        raise ValueError("unexpected template")
    return plain, fixed


def predict_pair(x, y, decimal, hexadecimal):
    parts(x, y)
    return x, y, unsigned(decimal, 32), unsigned(hexadecimal, 32)


def with_controls(groups):
    groups = tuple(tuple(g) for g in groups)
    if len(groups) != 6 or any(len(g) != 4 for g in groups):
        raise ValueError("six quartets required")
    main = sum(groups, ())
    if len(set(main)) != 24:
        raise ValueError("duplicate")
    for x, y in main:
        parts(x, y)
        if (x ^ y) & 65535 == 0:
            raise ValueError("no change in diagnostic")
    for g in groups:
        x, y = g[0]
        if x & (1 << 31) or y & 32768:
            raise ValueError("noncanonical group order")
        if g != tuple((x ^ a, y ^ b) for a in (0, 1 << 31) for b in (0, 32768)):
            raise ValueError("broken bit contrasts")
    # Keep D0 and upper D1 identical to the corresponding diagnostic. Set just low D1
    # to low D0. Select four distinct D0 values from two groups.
    controls = tuple((x, (y & 0xffff0000) | (x & 65535))
                     for g in groups[:2] for x, y in g[::2])
    if len(set(controls)) != 4:
        raise ValueError("duplicate controls")
    return main + controls


def compare(groups, records):
    expected = with_controls(groups)
    rows = tuple(records)
    for case, (x, y, a, b) in zip(expected, rows, strict=True):
        parts(x, y)
        if (x, y) != case:
            raise ValueError("input drift")
        for value in (a, b):
            if value is not None:
                parts(value, value)

    def exact(x, y):
        return (x & 0xffff0000) | (y & 65535)

    def tally(column):
        values = [r[column] for r in rows[:24]]
        counts = dict(correct=0, invalid=0, copied_wrong=0, preserve_error=0,
                      insert_error=0, responsive=0, correct_delta=0, both_correct=0)
        for (x, y), v in zip(expected[:24], values, strict=True):
            counts["copied_wrong"] += v == x
            if v is None:
                counts["invalid"] += 1
            elif v >> 16 != x >> 16:
                counts["preserve_error"] += 1
            elif v != exact(x, y):
                counts["insert_error"] += 1
            else:
                counts["correct"] += 1
        for i in range(0, 24, 2):
            a, b = values[i:i+2]
            if None not in (a, b):
                counts["responsive"] += a != b
                counts["correct_delta"] += a ^ b == 32768
                counts["both_correct"] += (a == exact(*expected[i]) and
                                           b == exact(*expected[i+1]))
        counts["control_correct"] = sum(r[column] == r[0] for r in rows[24:])
        counts["control_invalid"] = sum(r[column] is None for r in rows[24:])
        return counts

    return dict(decimal=tally(2), hexadecimal=tally(3),
                wins=sum(a != exact(x, y) == b for x, y, a, b in rows[:24]),
                losses=sum(a == exact(x, y) != b for x, y, a, b in rows[:24]))
