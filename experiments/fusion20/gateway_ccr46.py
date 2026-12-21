"""MC68000 CCR decomposition for the strict v46 register-only grammar.
The caller supplies admission and fallback. No model or external calls.
"""
import re
MASK32=(1<<32)-1
FLAGS="XNZVC"
FULL="New CCR as unsigned decimal (X=16 N=8 Z=4 V=2 C=1)?"

def forms():
    out={}
    for width,suffix in ((8,"B"),(16,"W"),(32,"L")):
        for name in ("ADD","SUB","CMP","AND","OR","EOR","ADDX","MOVE"):
            out[f"{name}.{suffix} D1,D0"]=(name,width,0)
        for name in ("NOT","NEG","CLR","TST"):
            out[f"{name}.{suffix} D0"]=(name,width,0)
        for count in (1,8):
            for name in ("ASR","ASL","LSR","LSL","ROXR","ROXL","ROR","ROL","ADDQ","SUBQ"):
                out[f"{name}.{suffix} #{count},D0"]=(name,width,count)
    out.update({"SWAP D0":("SWAP",32,0),"EXT.W D0":("EXT",16,0),
                "EXT.L D0":("EXT",32,0),"MOVEQ #-1,D0":("MOVEQ",32,-1)})
    assert len(out)==100
    return out

FORMS=forms()
P=re.compile(r"68000 (.{1,24})\. D0=([0-9]{1,10}), D1=([0-9]{1,10}), initial CCR=([0-9]{1,2})\. (.+)")
BIT=re.compile(r"New ([XNZVC]) bit only \(0 or 1\)\?")
def parse(q):
    if type(q) is not str or len(q)>180:return None
    m=P.fullmatch(q)
    if m is None:return None
    label,a,b,cc,target=m.groups()
    if label not in FORMS:return None
    x,y,f=int(a),int(b),int(cc)
    if max(x,y)>MASK32 or f>31:return None
    if target==FULL:flag=None
    else:
        z=BIT.fullmatch(target)
        if z is None:return None
        flag=z[1]
    return label,x,y,f,flag

def signed(x,w):
    return x-(1<<w) if x&(1<<(w-1)) else x

def decompose(label,d,src,old):
    op,w,n=FORMS[label]
    mask=(1<<w)-1;sign=1<<(w-1)
    a=d&mask;b=src&mask
    x=bool(old&16);c=v=False
    if op in ("ADD","ADDX","ADDQ"):
        if op=="ADDQ":b=n
        carry=int(x) if op=="ADDX" else 0
        total=a+b+carry;r=total&mask
        x=c=total>mask
        s=signed(a,w)+signed(b,w)+carry
        v=not -sign<=s<sign
    elif op in ("SUB","CMP","SUBQ","NEG"):
        if op=="SUBQ":b=n
        if op=="NEG":a,b=0,a
        r=(a-b)&mask;c=a<b
        s=signed(a,w)-signed(b,w);v=not -sign<=s<sign
        if op!="CMP":x=c
    elif op in ("ASR","ASL","LSR","LSL","ROXR","ROXL","ROR","ROL"):
        r=a
        for _ in range(n):
            before=bool(r&sign)
            if op.endswith("L"):
                c=before
                incoming=int(x) if op=="ROXL" else int(c) if op=="ROL" else 0
                r=((r<<1)|incoming)&mask
                if op=="ASL":v=v or before!=bool(r&sign)
            else:
                c=bool(r&1)
                incoming=int(x) if op=="ROXR" else int(c) if op=="ROR" else int(before) if op=="ASR" else 0
                r=(r>>1)|(incoming*sign)
            if op not in ("ROL","ROR"):x=c
    elif op=="MOVE":r=b
    elif op=="MOVEQ":r=mask
    elif op=="TST":r=a
    elif op=="CLR":r=0
    elif op=="SWAP":r=((a&65535)<<16)|(a>>16)
    elif op=="EXT":r=signed(a&((1<<(w//2))-1),w//2)&mask
    elif op=="EOR":r=a^b
    elif op=="AND":r=a&b
    elif op=="OR":r=a|b
    elif op=="NOT":r=a^mask
    else:raise ValueError("unsupported operation")
    z=r==0 and (op!="ADDX" or bool(old&4))
    return dict(X=int(x),N=int(bool(r&sign)),Z=int(z),V=int(v),C=int(c))

def packed(bits):
    return sum(bits[f]<<(4-i) for i,f in enumerate(FLAGS))

def ccr_trace(q):
    case=parse(q)
    if case is None:return None
    label,d,src,old,flag=case
    bits=decompose(label,d,src,old)
    return dict(answer=str(bits[flag] if flag else packed(bits)),complete=True,generation_performed=False)

def question(label,x,y,cc,flag=None):
    target=FULL if flag is None else f"New {flag} bit only (0 or 1)?"
    return f"68000 {label}. D0={x}, D1={y}, initial CCR={cc}. {target}"

def wrap(gateway,allowed,fallback=None):
    original=gateway.route if fallback is None else fallback
    def route(b,q,n,handler=None,started=None):
        messages=b.get("messages")
        if (gateway.MODE=="windows" and b.get("model")==gateway.AUTO
                and n>=128 and isinstance(messages,list) and len(messages)==1
                and messages[0]=={"role":"user","content":q}
                and set(b)<={"model","messages","max_tokens","stream"}
                and type(b.get("stream",False)) is bool):
            row=ccr_trace(q)
            if row is not None:
                try:admitted=allowed() is True
                except Exception:admitted=False
                if admitted:return row["answer"],"verified-ccr","stop"
        return original(b,q,n,handler,started)
    return route
