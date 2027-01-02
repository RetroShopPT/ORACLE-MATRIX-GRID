"""Branch trace arithmetic: compare direct PC prediction with a verified low-byte step."""
import random
import re
from collections import Counter

MASK = (1 << 24) - 1
PATTERN = re.compile(r"(?:[A-Z0-9_]+: )?PC after fetch=(\d+)\. Add signed 8-bit displacement encoded by low byte of (\d+)\. Wrap to 24 bits\.", re.ASCII)


def exact(pc, byte):
    if type(pc) is not int or not 0 <= pc <= MASK or type(byte) is not int or not 0 <= byte <= 255:
        raise ValueError("invalid input")
    return (pc + (byte if byte < 128 else byte - 256)) & MASK


def parse(text, maximum):
    if type(text) is str and re.fullmatch(r"[0-9]{1,10}", text.strip(), re.ASCII):
        value = int(text)
        if value <= maximum:
            return value
    return None


def key(row):
    m = PATTERN.fullmatch(row["prompt"])
    if not m:
        raise ValueError("unknown branch prompt")
    pc, raw = map(int, m.groups())
    if not 0 <= pc <= MASK or not 0 <= raw < 2**32 or str(exact(pc, raw % 256)) != row["answer"]:
        raise ValueError("invalid branch label")
    return pc, raw % 256


def proposals(seed=731, pairs=64):
    rng = random.Random(seed)
    for i in range(pairs):
        pc = rng.randrange(250000, 900000)
        high = rng.randrange(1, 256) * 256
        # The same PC and high byte are paired with positive and negative offsets.
        for byte in (rng.randrange(1, 128), rng.randrange(128, 256)):
            raw = high + byte
            yield dict(domain="m68k", family="branch", pc=pc, raw=raw,
                       prompt=f"M68K: PC after fetch={pc}. Add signed 8-bit displacement encoded by low byte of {raw}. Wrap to 24 bits.",
                       step=f"M68K: Return the unsigned low byte (bits 7..0) of {raw} as a decimal integer.",
                       answer=str(exact(pc, byte)))


def select(bank_rows, previous, practice, seed=731, pairs=12):
    if type(pairs) is not int or not 1 <= pairs <= 32:
        raise ValueError("invalid panel size")
    seen = {key(r) for r in bank_rows if r["family"] == "branch"}
    seen.update(key(r) for r in previous if r["family"] == "branch")
    for r in practice:
        if PATTERN.fullmatch(r["prompt"]):
            seen.add(key(r))
    pool = list(proposals(seed))
    selected = []
    for i in range(0, len(pool), 2):
        group = pool[i:i+2]
        keys = [key(r) for r in group]
        if all(k not in seen for k in keys):
            selected.extend(group)
            seen.update(keys)
            if len(selected) == 2*pairs:
                return selected
    raise ValueError("insufficient disjoint pairs")


def score(panel, outputs):
    if not panel or len({key(r) for r in panel}) != len(panel):
        raise ValueError("duplicate or empty panel")
    counters = {}
    diagnostics = []
    for i, (row, record) in enumerate(zip(panel, outputs, strict=True)):
        if record[0] != i:
            raise ValueError("out-of-order result")
        pc, byte = key(row)
        direct = parse(record[1], MASK)
        low = parse(record[2], 255)
        assisted = exact(pc, low) if low is not None else None
        truth = int(row["answer"])
        a, b = direct == truth, assisted == truth
        delta = (direct - pc) & MASK if direct is not None else None
        first = ("invalid" if low is None else "sign" if (low >= 128) != (byte >= 128)
                 else "magnitude" if low != byte else "correct")
        values = dict(n=1,direct=int(a),assisted=int(b),step_exact=int(low==byte),
                      direct_invalid=int(direct is None),step_invalid=int(low is None),
                      direct_copied_pc=int(delta==0),wins=int(b and not a),losses=int(a and not b))
        for group in ("all", "negative" if byte >= 128 else "positive"):
            counters.setdefault(group, Counter()).update(values)
        diagnostics.append(first)
    return dict(groups={k:dict(v) for k,v in counters.items()}, first_divergence=dict(Counter(diagnostics)))
