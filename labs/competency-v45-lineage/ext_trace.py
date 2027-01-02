"""Opt-in V45 EXT.L diagnostic for explicit numeric traces, without model text."""
from v45_semantic_audit import keys

OP = "EXT.L D0"
STAGES = ("word", "sign", "fill", "write")
WIDTHS = (16, 1, 16, 32)


def diagnose(item, steps):
    """Return (correct destination, first observed mismatch or unknown).

    steps = (low halfword, sign bit, upper halfword, unsigned destination).
    A scalar destination has no step evidence. A valid final answer does
    not erase earlier divergence. Never infer a cause from the result alone.
    """
    if (type(item) is not dict or type(item.get("prompt")) is not str
            or len(item["prompt"]) > 256 or type(item.get("answer")) is not str
            or len(item["answer"]) > 10):
        raise ValueError("invalid evaluation row")
    family, (op, operands), _ = keys(item)
    if family != "execute" or op != OP:
        raise ValueError("expected EXT.L execution")
    if type(steps) is int:
        if not 0 <= steps < 2**32:
            raise ValueError("invalid destination")
        return steps == int(item["answer"]), "unknown"
    if (type(steps) not in (tuple, list) or len(steps) != len(WIDTHS)
            or any(type(v) is not int or not 0 <= v < 1 << bits
                   for v, bits in zip(steps, WIDTHS))):
        raise ValueError("invalid numeric trace")
    word, = operands
    sign = word >> 15
    fill = sign * 65535
    result = fill << 16 | word
    if str(result) != item["answer"]:
        raise ValueError("inconsistent references")
    for stage, actual, expected in zip(STAGES, steps, (word, sign, fill, result)):
        if actual != expected:
            return steps[-1] == result, stage
    return True, "ok"
