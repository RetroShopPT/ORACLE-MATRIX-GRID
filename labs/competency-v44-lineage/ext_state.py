"""MC68000 EXT.W D0, register and five CCR bits only."""
from ext_steps import trace
from lineage_panel import require

FLAGS = ("X", "N", "Z", "V", "C")


def validate(d, ccr):
    require(type(d) is int and 0 <= d < 2**32)
    require(type(ccr) is int and 0 <= ccr < 32)


def state(d, ccr):
    validate(d, ccr)
    _, sign, _, word = trace(d)
    return (d & 0xFFFF0000) | word, (ccr & 16) | (sign << 3) | ((word == 0) << 2)


def compare(d, ccr, observed, flags):
    """Report differences in comparison order, not inferred execution order."""
    validate(observed, flags)
    expected, expected_flags = state(d, ccr)
    diff = expected ^ observed
    fields = []
    if diff & 65535:
        fields.append("word")
    if diff >> 16:
        fields.append("upper")
    fields.extend(name for i, name in enumerate(FLAGS)
                  if (flags ^ expected_flags) & (16 >> i))
    return tuple(fields)
