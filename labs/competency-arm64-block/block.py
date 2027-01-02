"""Bounded A64 ADD/EOR block competency (W registers only, no flags)."""
import re
MASK=0xffffffff
def _u32(v):
    if type(v) is not int or not 0<=v<=MASK:
        raise ValueError("u32 required")
    return v
def solve(x,y):
    x,y=_u32(x),_u32(y)
    intermediate=(x+y)&MASK
    return intermediate, intermediate^y
def compose(intermediate,y):
    return _u32(intermediate)^_u32(y)
def prompt(x,y):
    _u32(x);_u32(y)
    return f"W0={x}, W1={y}. add w0,w0,w1; eor w0,w0,w1; Unsigned W0?"
def first_prompt(x,y):
    _u32(x);_u32(y)
    return f"W0={x}, W1={y}. add w0,w0,w1. Unsigned W0?"
def parse(text):
    if not isinstance(text,str):return None
    s=text.strip()
    if not re.fullmatch(r"(?:0|[1-9][0-9]{0,9})",s):return None
    v=int(s)
    return v if v<=MASK else None
def assess(rows,direct,substep):
    if not len(rows)==len(direct)==len(substep): raise ValueError("length mismatch")
    d=[];a=[];sub=[];fmt_d=fmt_s=0
    for (x,y),p,q in zip(rows,direct,substep):
        intermediate,target=solve(x,y)
        dval,sval=parse(p),parse(q)
        fmt_d+=dval is None;fmt_s+=sval is None
        d.append(dval==target)
        sub.append(sval==intermediate)
        a.append(sval is not None and compose(sval,y)==target)
    return dict(n=len(rows),direct=sum(d),substep=sum(sub),assisted=sum(a),
                direct_format_error=fmt_d,substep_format_error=fmt_s,
                gains=sum(b and not a for a,b in zip(d,a)),regressions=sum(a and not b for a,b in zip(d,a)),all_tool=len(rows))
