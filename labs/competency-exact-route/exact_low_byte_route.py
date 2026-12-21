"""Opt-in shadow route for an unambiguous unsigned low-byte request.

No mutation of the supplied gateway, request, model or scheduler.
The caller supplies the existing admission/pause policy as allowed().
"""
import re

PREFIX = "What is the unsigned low byte (least significant 8 bits) of "
PATTERN = re.compile(re.escape(PREFIX) + r"(0x[0-9A-F]{8}|0|[1-9][0-9]{0,9})\?", re.ASCII)
KEYS = {"model", "messages", "max_tokens", "stream"}

def answer(question):
    if type(question) is not str or len(question) > 100:
        return None
    match = PATTERN.fullmatch(question)
    if not match:
        return None
    token = match[1]
    word = int(token, 16 if token.startswith("0x") else 10)
    if word >= 2**32:
        return None
    return str(word & 255)

def wrap(gateway, allowed):
    original = gateway.route
    def route(b, q, n, handler=None, started=None):
        if (gateway.MODE == "windows" and type(b) is dict
                and set(b) <= KEYS and b.get("model") == gateway.AUTO
                and type(n) is int and 16 <= n <= 512
                and type(b.get("max_tokens")) is int and 16 <= b["max_tokens"] <= 512
                and type(b.get("stream", False)) is bool
                and type(b.get("messages")) is list
                and b["messages"] == [{"role": "user", "content": q}]
                and type(q) is str):
            result = answer(q)
            if result is not None and allowed():
                return result, "verified-knowledge", "stop"
        return original(b, q, n, handler, started)
    return route
