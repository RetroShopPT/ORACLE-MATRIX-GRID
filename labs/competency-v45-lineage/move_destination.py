"""Diagnostic of destination offset, for D0 data only. No flags or memory."""
import random
from move_word import parts


def cases(excluded):
    """Twelve operand pairs, no 16-bit value reused, even in a different role."""
    used = set()
    for x, y in excluded:
        parts(x, y)
        used.update((x >> 16, x & 65535, y >> 16, y & 65535))
    # A full permutation of the word space, grouped without replacement.
    words = list(range(65536))
    random.Random(2027010213).shuffle(words)
    usable = [w for w in words if w not in used]
    if len(usable) < 48:
        raise ValueError("insufficient disjoint words")
    out = []
    for i in range(12):
        a,b,c,d = usable[i*4:i*4+4]
        x, y = a*65536 + b, c*65536 + d
        for offset in ((0,16) if i % 2 == 0 else (16,0)):
            out.append((x, y, offset))
    return tuple(out)


def insert(x, y, offset):
    parts(x, y)
    if type(offset) is not int or offset not in (0, 16):
        raise ValueError("invalid destination")
    return (x & ~(65535 << offset)) | ((y & 65535) << offset)


def requests(x, y, offset):
    insert(x, y, offset)
    code = "MOVE.W D1,D0" if offset == 0 else "SWAP D0; MOVE.W D1,D0; SWAP D0"
    prefix = (f"NEO68000 {code} (D0=w0, D1=w1). Ignore flags. "
              f"w0={x}, w1={y}. ")
    return (prefix + "After the complete sequence, unsigned w0?",
            *(prefix + "Which equivalent ARM64 instruction for all inputs? "
              f"1) bfi w0,w1,#{a},#16 2) bfi w0,w1,#{b},#16 Return option number."
              for a,b in ((0,16),(16,0))))


def parse(text):
    if type(text) is str and text.strip() in ("1", "2"):
        return int(text)
    return None


def evaluate(panel, records):
    panel = tuple(panel)
    if len(panel) != 24:
        raise ValueError("expected 12 pairs")
    used = set()
    state = dict(direct=0, first=0, reverse=0, invalid=0, stable=0,
                 stable_wrong=0, low=0, high=0, wins=0, losses=0,
                 direct_pairs=0, stable_pairs=0, constant_pairs=0)
    for i, (case,row) in enumerate(zip(panel, records, strict=True)):
        x,y,k,d,a,b = row
        target = insert(x,y,k)
        if case != (x,y,k) or k != (0,16,16,0)[i%4]:
            raise ValueError("input drift")
        if not i%2:
            start = x,y
            used.update((x>>16,x&65535,y>>16,y&65535))
            if len(used) != 4*(1+i//2):
                raise ValueError("repeated word")
        elif start != (x,y):
            raise ValueError("broken pair")
        if d is not None:
            parts(d,d)
        for v in (a,b):
            if v is not None and (type(v) is not int or v not in (1,2)):
                raise ValueError("invalid option")
        direct = d == target
        first = a == 1+k//16
        reverse = b == 2-k//16
        stable = first and reverse
        state["direct"] += direct
        state["first"] += first
        state["reverse"] += reverse
        state["invalid"] += (a is None)+(b is None)
        state["stable"] += stable
        state["stable_wrong"] += (a,b) == (2-k//16,1+k//16)
        state["high" if k else "low"] += stable
        state["wins"] += stable and not direct
        state["losses"] += direct and not stable
        if i%2:
            state["direct_pairs"] += prev_d and direct
            state["stable_pairs"] += prev_s and stable
            state["constant_pairs"] += prev_ab == (a,b) and (a,b) in ((1,2),(2,1))
        prev_d,prev_s,prev_ab = direct,stable,(a,b)
    return state
