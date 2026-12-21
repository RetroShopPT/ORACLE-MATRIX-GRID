"""Opt-in local reference layer for the existing validated Web handler."""
import re
from fusion20 import batch

def wrap(gateway, allowed, lookup):
    original = gateway.route
    def route(b, q, n, handler=None, started=None):
        messages = b.get("messages")
        if (gateway.MODE == "windows" and b.get("model") == gateway.AUTO
                and n >= 128 and isinstance(messages, list) and len(messages) == 1
                and messages[0] == {"role":"user","content":q}
                and set(b) <= {"model","messages","max_tokens","stream"}
                and len(q) <= 200 and re.fullmatch(
                    r"O que significa a flag [XNZVC] no 68000[?]", q, re.I)):
            row = batch([q], allowed=allowed, lookup=lookup)[0]
            if row["status"] == "answered":
                return row["answer"], "fusion20-reference", "stop"
        return original(b,q,n,handler,started)
    return route
