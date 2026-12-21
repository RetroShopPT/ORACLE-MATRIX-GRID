"""Opt-in exact answers for ten MC68000 v44 single-instruction trace forms."""
import re
from fusion20 import batch
from trace_tool import resolve as resolve_previous

UINT32_MAX = (1 << 32) - 1
N = r"([0-9]{1,10})"
FORMS = (
    rf"MOVE\.B D1,D0\. D0={N}, D1={N}\. Unsigned D0\?",
    rf"ADD\.B D1,D0\. D0={N}, D1={N}\. Carry bit C\?",
    rf"SUB\.B D1,D0\. D0={N}, D1={N}\. Borrow bit C\?",
    rf"TST\.B D0 with D0={N}\. Negative bit N\?",
    rf"EXT\.W D0 with D0={N}\. Low word unsigned\?",
    rf"SWAP D0 with D0={N}\. New low word\?",
    rf"LSR\.W #1,D0 with D0={N}\. New carry bit\?",
    rf"MOVE\.L D0,\(A0\) with D0={N}\. First byte at aligned A0\?",
    rf"ROL\.B #1,D0 with D0={N}\. Low byte unsigned\?",
    rf"AND\.W D1,D0 with D0={N}, D1={N}\. Low word unsigned\?",
)
PATTERNS = tuple(re.compile("MC68000: " + f) for f in FORMS)

def trace44(question):
    if type(question) is not str or len(question)>200:
        return None
    for op, pattern in enumerate(PATTERNS):
        match = pattern.fullmatch(question)
        if match is None:
            continue
        args = tuple(map(int,match.groups()))
        if any(x>UINT32_MAX for x in args):
            return None
        x,y = args if len(args)==2 else (args[0],0)
        low=x&255
        b=y&255
        value=(
            (x&0xffffff00)|b,
            int(low+b>255),
            int(low<b),
            (low>>7)&1,
            (low|0xff00) if low&128 else low,
            x>>16,
            x&1,
            x>>24,
            ((low<<1)|(low>>7))&255,
            (x&y)&65535,
        )[op]
        return dict(answer=str(value),complete=True,generation_performed=False)
    return None

def resolve44(question):
    return trace44(question) or resolve_previous(question)

def batch44(questions,allowed):
    return batch(questions,allowed=allowed,lookup=resolve44)
