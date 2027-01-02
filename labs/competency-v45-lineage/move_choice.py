"""Balanced diagnostic of operation selection, excluding flags and memory."""
from itertools import permutations
from move_word import parts

OPS = ("bfi w0,w1,#0,#16", "bfi w0,w1,#16,#16",
       "bfxil w0,w1,#16,#16", "bfi w0,w1,#0,#8")
ORDERS = tuple(sorted(permutations(range(4)), key=lambda row: row.index(0)))


def execute(x, y, op):
    """Only numeric indices are allowed, never arbitrary instructions."""
    parts(x, y)
    if type(op) is not int or op not in range(4):
        raise ValueError("invalid operation")
    shift, start, width = ((0, 0, 16), (16, 0, 16), (0, 16, 16), (0, 0, 8))[op]
    mask = (1 << width) - 1
    return (x & ~(mask << shift)) | (((y >> start) & mask) << shift)


def order(index, reverse):
    if type(index) is not int or index not in range(24) or type(reverse) is not bool:
        raise ValueError("invalid order")
    # Spread the correct positions evenly within each batch of four.
    group, offset = divmod(index, 4)
    row = ORDERS[((offset + group) % 4) * 6 + group]
    return row[::-1] if reverse else row


def requests(index, x, y):
    parts(x, y)
    prefix = ("NEO68000 MOVE.W D1,D0 (D0=w0, D1=w1). Ignore flags. "
              f"w0={x}, w1={y}. Which equivalent ARM64 instruction for all inputs? ")
    return tuple(prefix + " ".join(f"{n}) {OPS[op]}" for n, op in
                                   enumerate(order(index, rev), 1)) + " Return option number."
                 for rev in (False, True))


def parse(text):
    if type(text) is str and text.strip() in ("1", "2", "3", "4"):
        return int(text)
    return None


def evaluate(cases, records):
    cases = tuple(cases)
    if len(cases) != 24 or len(set(cases)) != 24:
        raise ValueError("need 24 distinct cases")
    out = dict(direct=0, selected=[0, 0], numeric=[0, 0], invalid=[0, 0],
               same_position=0, same_operation=0, stable_correct=0,
               stable_wrong=0, wins=0, losses=0, ambiguous=0)
    for i, (case, row) in enumerate(zip(cases, records, strict=True)):
        x, y, d, a, b = row
        parts(x, y)
        if case != (x, y):
            raise ValueError("input drift")
        if d is not None:
            parts(d, d)
        truth = int.from_bytes(x.to_bytes(4, "big")[:2] + y.to_bytes(4, "big")[2:], "big")
        out["ambiguous"] += sum(execute(x, y, k) == truth for k in range(4)) > 1
        out["direct"] += d == truth
        ops = []
        for j, choice in enumerate((a, b)):
            if choice is None:
                out["invalid"][j] += 1
                continue
            if type(choice) is not int or choice not in range(1, 5):
                raise ValueError("invalid typed choice")
            op = order(i, bool(j))[choice - 1]
            ops.append(op)
            out["selected"][j] += op == 0
            out["numeric"][j] += execute(x, y, op) == truth
        stable = ops == [0, 0]
        out["same_position"] += a is not None and a == b
        out["same_operation"] += len(ops) == 2 and ops[0] == ops[1]
        out["stable_correct"] += stable
        out["stable_wrong"] += len(ops) == 2 and ops[0] == ops[1] != 0
        out["wins"] += stable and d != truth
        out["losses"] += not stable and d == truth
    return out
