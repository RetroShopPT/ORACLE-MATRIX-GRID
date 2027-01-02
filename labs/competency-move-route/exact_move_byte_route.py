"""Strict opt-in MOVE.B D1,D0 shadow extension; never installed into production by this module."""
import re
PATTERN=re.compile(r"MC68000: MOVE\.B D1,D0\. D0=0x([0-9A-F]{8}), D1=0x([0-9A-F]{8}), CCR=0x([0-9A-F]{2})\. Final D0 and CCR\?",re.ASCII)
KEYS={"model","messages","max_tokens","stream"}
def answer(question):
    if type(question) is not str or len(question)>100:return None
    m=PATTERN.fullmatch(question)
    if not m:return None
    d,s,cc=(int(x,16) for x in m.groups())
    if cc>=32:return None
    byte=s&255
    return f"D0={(d&0xffffff00)|byte:08X} CCR={(cc&16)|(8 if byte&128 else 0)|(4 if byte==0 else 0):02X}"
def wrap(gateway,allowed):
    original=gateway.route
    def route(b,q,n,handler=None,started=None):
        if (gateway.MODE=="windows" and type(b) is dict
            and set(b)<=KEYS and b.get("model")==gateway.AUTO
            and type(n) is int and 24<=n<=512
            and type(b.get("max_tokens")) is int and b["max_tokens"]==n
            and type(b.get("stream",False)) is bool
            and type(q) is str and type(b.get("messages")) is list
            and b["messages"]==[{"role":"user","content":q}]):
            result=answer(q)
            if result is not None and allowed():
                return result,"verified-knowledge","stop"
        return original(b,q,n,handler,started)
    return route
