"""Strict opt-in shadow route for an A64 ADD/EOR block (W registers only).

No installation or scheduler changes. Caller supplies the existing admission policy.
"""
import re
from block import solve

PATTERN = re.compile(
    r"W0=(0|[1-9][0-9]{0,9}), W1=(0|[1-9][0-9]{0,9})\. "
    r"add w0,w0,w1; eor w0,w0,w1; Unsigned W0\?", re.ASCII)
KEYS = {"model", "messages", "max_tokens", "stream"}

def answer(question):
    if type(question) is not str or len(question) > 100:
        return None
    match = PATTERN.fullmatch(question)
    if not match:
        return None
    x, y = map(int, match.groups())
    if max(x, y) > 0xffffffff:
        return None
    return str(solve(x, y)[1])

def wrap(gateway, allowed):
    original = gateway.route
    def route(b, q, n, handler=None, started=None):
        if (gateway.MODE == "windows" and type(b) is dict
                and set(b) <= KEYS and b.get("model") == gateway.AUTO
                and type(n) is int and 24 <= n <= 512
                and type(b.get("max_tokens")) is int and b["max_tokens"] == n
                and type(b.get("stream", False)) is bool
                and type(q) is str and type(b.get("messages")) is list
                and b["messages"] == [{"role": "user", "content": q}]):
            result = answer(q)
            if result is not None:
                try:
                    admitted = allowed() is True
                except Exception:
                    admitted = False
                if admitted:
                    return result, "verified-knowledge", "stop"
        return original(b, q, n, handler, started)
    return route
