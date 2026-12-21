"""Opt-in strict MC68000 trace route for the Windows Morpheus Web handler."""
from trace44 import trace44

def wrap(gateway, allowed, fallback=None):
    original=gateway.route if fallback is None else fallback
    def route(b,q,n,handler=None,started=None):
        messages=b.get("messages")
        if (gateway.MODE=="windows" and b.get("model")==gateway.AUTO
                and n>=128 and isinstance(messages,list) and len(messages)==1
                and messages[0]=={"role":"user","content":q}
                and set(b)<={"model","messages","max_tokens","stream"}
                and type(b.get("stream",False)) is bool
                and type(q) is str and len(q)<=200):
            # Pure bounded recognition first: misses do not add resource-check I/O
            # to unrelated requests. A hit is served only after the admission gate.
            row=trace44(q)
            if row is not None:
                try:
                    admitted=allowed() is True
                except Exception:
                    admitted=False
                if admitted:
                    return row["answer"],"verified-knowledge","stop"
        return original(b,q,n,handler,started)
    return route
