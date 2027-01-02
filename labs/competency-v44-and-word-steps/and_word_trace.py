"""Experimental MC68000 AND.W low-word step verification (no flags or training)."""
import re,random,json,hashlib
from collections import Counter
MASK=65535
FIELDS=("d0_low","d1_low","d0_high","d1_high","and_low","and_high","result")
PAIR=re.compile(r"D0=(\d+),?\s+D1=(\d+)",re.I)

def pair_key(x,y):
    if type(x) is not int or type(y) is not int or not 0<=x<2**32 or not 0<=y<2**32:
        raise ValueError("u32 operands required")
    return tuple(sorted((x&MASK,y&MASK)))

def steps(x,y):
    pair_key(x,y)
    a,b=x&255,y&255
    c,d=(x>>8)&255,(y>>8)&255
    return dict(zip(FIELDS,(a,b,c,d,a&b,c&d,((c&d)<<8)|(a&b))))

def verify(x,y,record):
    expected=steps(x,y)
    if type(record) is not dict or set(record)!=set(FIELDS):
        return "shape"
    for k in FIELDS:
        if type(record[k]) is not int or record[k]!=expected[k]:
            return k
    return "correct"

def final_only(x,y,record):
    return type(record) is dict and type(record.get("result")) is int and record["result"]==((x&y)&MASK)

def classify(x,y,value):
    a,b=x&MASK,y&MASK
    if type(value) is not int or not 0<=value<=MASK: return "invalid"
    if value==a&b:return "correct"
    for v,n in ((a,"copy_d0"),(b,"copy_d1"),(a|b,"or"),(a^b,"xor")):
        if value==v:return n
    return "other"

def projected_rows(rows):
    for row in rows:
        if row.get("domain")!="m68k":continue
        m=PAIR.search(row["prompt"])
        if m:yield pair_key(*map(int,m.groups()))
        elif isinstance(row.get("operands"),list) and len(row["operands"])==2:
            x,y=row["operands"]
            if type(x) is int and type(y) is int and 0<=x<2**32 and 0<=y<2**32:yield pair_key(x,y)

def panel(blocked,seed,count=12):
    if type(count) is not int or not 1<=count<=128:raise ValueError("count")
    excluded=set(blocked);rng=random.Random(seed);out=[]
    for _ in range(10000):
        a,b=rng.getrandbits(16),rng.getrandbits(16)
        # Each operation and each copied operand must be distinguishable.
        if len({a,b,a&b,a|b,a^b})!=5:continue
        key=pair_key(a,b)
        if key in excluded:continue
        excluded.add(key)
        # Independent contrast: swap word operands and alter irrelevant D0 high word.
        h1,h2=rng.sample(range(1,65536),2)
        for x,y in ((h1<<16|a,b),(h2<<16|b,a)):
            out.append({"d0":x,"d1":y,"group":len(out)//2,
                        "prompt":f"MC68000: AND.W D1,D0. D0={x}, D1={y}. Low word unsigned?"})
        if len(out)==2*count:return out
    raise ValueError("insufficient panel")

def variants(x,y):
    good=steps(x,y)
    yield "correct",good
    for field in FIELDS[:-1]:
        bad=dict(good);bad[field]^=1
        yield field,bad
    for kind,value in (("copy_d0",x&MASK),("copy_d1",y&MASK),("or",(x|y)&MASK),("xor",(x^y)&MASK)):
        bad=dict(good);bad["result"]=value
        if value!=good["result"]:yield "result",bad
    bad=dict(good);bad["d0_low"]=True
    yield "d0_low",bad
    bad=dict(good);bad.pop("and_low")
    yield "shape",bad

def benchmark(rows):
    c=Counter()
    for row in rows:
        x,y=row["d0"],row["d1"]
        for expected,record in variants(x,y):
            truth=expected=="correct"
            direct=final_only(x,y,record)
            predicted=verify(x,y,record)
            c["cases"]+=1;c["baseline_correct"]+=direct==truth
            c["candidate_correct"]+=predicted==expected
            c["baseline_false_accept"]+=direct and not truth
            c["baseline_false_reject"]+=not direct and truth
            c["candidate_false_accept"]+=predicted=="correct" and not truth
            c["candidate_false_reject"]+=predicted!="correct" and truth
            c["first_divergence_correct"]+=predicted==expected and not truth
    return dict(c)
