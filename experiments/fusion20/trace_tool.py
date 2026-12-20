"""Exact single-instruction integer results for the OLIE practice grammar."""
import re
from fusion20 import batch, windows_lookup

OPS = {
    "D": ("ADD.L D1,D0","SUB.L D1,D0","AND.L D1,D0","OR.L D1,D0","EOR.L D1,D0",
          "SWAP D0","MOVE.B D1,D0","MOVE.W D1,D0","EXT.L D0","NOT.L D0"),
    "W": ("add w0,w0,w1","sub w0,w0,w1","and w0,w0,w1","orr w0,w0,w1","eor w0,w0,w1",
          "ror w0,w0,#16","bfi w0,w1,#0,#8","bfi w0,w1,#0,#16","sxth w0,w0","mvn w0,w0")
}
PATTERN = re.compile(r"(?P<reg>[DW])0=([0-9]{1,10}), (?P=reg)1=([0-9]{1,10})\. (.{1,24})\. Unsigned (?P=reg)0\?")
MASK=(1<<32)-1

def trace(q):
    m=PATTERN.fullmatch(q)
    if not m:return None
    r,a,b,op=m.groups()
    if op not in OPS[r]:return None
    x,y=int(a),int(b)
    if max(x,y)>MASK:return None
    value=(x+y,x-y,x&y,x|y,x^y,(x<<16)|(x>>16),
           (x&~255)|(y&255),(x&~65535)|(y&65535),
           ((x&65535)^32768)-32768,~x)[OPS[r].index(op)]&MASK
    return dict(answer=str(value),complete=True,generation_performed=False)

def resolve(q):
    return trace(q) or windows_lookup(q)

def practice_batch(questions,allowed):
    return batch(questions,allowed=allowed,lookup=resolve)
