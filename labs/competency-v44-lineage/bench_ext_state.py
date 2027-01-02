"""Same projected word vs register plus CCR. Synthetic mutations only."""
from collections import Counter
import json
import sys

from ext_state import compare, state
from ext_steps import grade
from lineage_panel import require


def vectors():
    for base in (0x1234FF00, 0xABCD0000):
        for byte in range(256):
            for flags in range(32):
                signed = int.from_bytes(bytes([byte]), "big", signed=True)
                reg = base - base % 65536 + signed % 65536
                ccr = 16 * (flags // 16) + (8 if signed < 0 else 4 if not signed else 0)
                yield base + byte, flags, reg, ccr


def measure(records):
    counts = Counter()
    for expected, row in zip(vectors(), records, strict=True):
        require(row == expected)
        d, c, r, f = row
        require(state(d, c) == (r, f))
        require(not compare(d, c, r, f))
        counts["clean"] += 1
        for field, reg, flags in (
            ("word", r ^ 1, f), ("upper", r ^ 65536, f),
            ("X", r, f ^ 16), ("N", r, f ^ 8), ("Z", r, f ^ 4),
            ("V", r, f ^ 2), ("C", r, f ^ 1),
        ):
            baseline, _ = grade(d, r & 65535, (reg & 65535,))
            delta = compare(d, c, reg, flags)
            require(delta == (field,))
            counts["projected_misses"] += int(baseline)
            counts["state_misses"] += int(not delta)
            counts["localized"] += int(delta == (field,))
    return dict(counts)


if __name__ == "__main__":
    rows = (tuple(map(int, line.split())) for line in sys.stdin)
    print(json.dumps(measure(rows)))
