"""Paired V45 SUB.L data-only transfer. Evaluation only; no model training."""
import random
import re
from collections import Counter
MASK = (1 << 32) - 1
SUB = re.compile(r"NEO(?:68000|68010|68020|68030|68040|68060) SUB\.L D1,D0 \(D0=w0, D1=w1\)\. Ignore flags\. w0=(\d+), w1=(\d+)\. After sub w0,w0,w1 unsigned w0\?", re.ASCII)


def exact(x,y):
    if any(type(n) is not int or not 0 <= n <= MASK for n in (x,y)):
        raise ValueError("invalid u32")
    return (x-y) & MASK


def key(row):
    m = SUB.fullmatch(row["prompt"])
    if m is None:
        return None
    x,y = map(int,m.groups())
    if row.get("domain") != "arm64" or row.get("family") != "execute" or row["answer"] != str(exact(x,y)):
        raise ValueError("invalid SUB row")
    if "operands" in row and (type(row["operands"]) is not list or len(row["operands"]) != 2 or any(type(n) is not int for n in row["operands"]) or row["operands"] != [x,y]):
        raise ValueError("operand metadata differs from prompt")
    # Both orders must be excluded, rather than only the literal string.
    return tuple(sorted((x,y)))


def row(x,y):
    return dict(domain="arm64",family="execute",operands=[x,y],
        prompt=f"NEO68000 SUB.L D1,D0 (D0=w0, D1=w1). Ignore flags. w0={x}, w1={y}. After sub w0,w0,w1 unsigned w0?",
        answer=str(exact(x,y)))


def proposals(seed=814,pairs=96):
    rng=random.Random(seed)
    used=set()
    for i in range(pairs):
        while True:
            x,y=sorted((rng.getrandbits(32),rng.getrandbits(32)))
            if x+65536<y and y-x!=1<<31 and not {x,y}&used:
                break
        used.update((x,y))
        yield from (row(x,y),row(y,x)) if i%2==0 else (row(y,x),row(x,y))


def select(bank,practice,seed=814,pairs=12):
    if type(pairs) is not int or not 1<=pairs<=32:
        raise ValueError("invalid pair count")
    blocked=set()
    for rows in (bank,practice):
        for r in rows:
            if (k:=key(r)) is not None:
                blocked.add(k)
    pool=list(proposals(seed));panel=[]
    for i in range(0,len(pool),2):
        a,b=pool[i:i+2];k=key(a)
        if k!=key(b) or a["operands"]!=list(reversed(b["operands"])):
            raise ValueError("invalid contrast")
        if k not in blocked:
            panel.extend((a,b));blocked.add(k)
            if len(panel)==2*pairs:
                return panel
    raise ValueError("not enough disjoint pairs")


def parse(s):
    if type(s) is str and re.fullmatch(r"[0-9]{1,10}",s.strip(),re.ASCII):
        n=int(s.strip())
        if n<=MASK:
            return n
    return None


def score(panel,records):
    if len(panel)!=len(records) or not panel or len(panel)%2:
        raise ValueError("wrong record count")
    names=("parent","candidate")
    fields=("correct","invalid","wrap_correct","nowrap_correct","both","inverse","copied_d0","copied_d1")
    counts=Counter(dict.fromkeys(["n","pairs","wins","losses"]+[n+"_"+f for n in names for f in fields],0))
    seen=set()
    for i in range(0,len(panel),2):
        a,b=panel[i:i+2];k=key(a)
        if k in seen or key(b)!=k or a["operands"]!=list(reversed(b["operands"])) or k[0]==k[1]:
            raise ValueError("invalid pair")
        seen.add(k);pair=[]
        for j,(idx,p,c) in enumerate(records[i:i+2]):
            if idx!=i+j:
                raise ValueError("record order")
            r=panel[idx];x,y=r["operands"];truth=exact(x,y);values=(parse(p),parse(c));pair.append((truth,values))
            counts["n"]+=1;counts["wins"]+=values[1]==truth and values[0]!=truth;counts["losses"]+=values[0]==truth and values[1]!=truth
            for n,v in zip(names,values):
                counts[n+"_correct"]+=v==truth
                counts[n+"_invalid"]+=v is None
                counts[n+("_wrap_correct" if x<y else "_nowrap_correct")]+=v==truth
                counts[n+"_copied_d0"]+=v==x and v!=truth
                counts[n+"_copied_d1"]+=v==y and v!=truth
        counts["pairs"]+=1
        for j,n in enumerate(names):
            p,c=pair[0][1][j],pair[1][1][j]
            counts[n+"_both"]+=p==pair[0][0] and c==pair[1][0]
            counts[n+"_inverse"]+=p is not None and c is not None and (p+c)&MASK==0
    return dict(counts)
