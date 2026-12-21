"""Strict opt-in translation execution route for the v45 result-only grammar."""
import re
from trace_tool import OPS, trace

CPUS=(68000,68010,68020,68030,68040,68060)
PATTERN=re.compile(r"NEO(68000|68010|68020|68030|68040|68060) (.{1,24}) \(D0=w0, D1=w1\)\. Ignore flags\. w0=([0-9]{1,10}), w1=([0-9]{1,10})\. After (.{1,24}) unsigned w0\?")

def parse(q):
    if type(q) is not str or len(q)>180:return None
    m=PATTERN.fullmatch(q)
    if m is None:return None
    cpu,mc,a,b,arm=m.groups()
    if mc not in OPS["D"]:return None
    i=OPS["D"].index(mc)
    if arm!=OPS["W"][i]:return None
    x,y=int(a),int(b)
    if max(x,y)>0xffffffff:return None
    return i,x,y

def translated_trace(q):
    case=parse(q)
    if case is None:return None
    i,x,y=case
    return trace(f"W0={x}, W1={y}. {OPS['W'][i]}. Unsigned W0?")

def wrap(gateway,allowed,fallback=None):
    original=gateway.route if fallback is None else fallback
    def route(b,q,n,handler=None,started=None):
        messages=b.get("messages")
        if (gateway.MODE=="windows" and b.get("model")==gateway.AUTO
                and n>=128 and isinstance(messages,list) and len(messages)==1
                and messages[0]=={"role":"user","content":q}
                and set(b)<={"model","messages","max_tokens","stream"}
                and type(b.get("stream",False)) is bool):
            row=translated_trace(q)
            if row is not None:
                try:admitted=allowed() is True
                except Exception:admitted=False
                if admitted:return row["answer"],"verified-translation","stop"
        return original(b,q,n,handler,started)
    return route
