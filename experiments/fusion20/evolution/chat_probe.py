"""One-shot diagnostic for a synthetic, non-streaming coding reply.

Only pass independently verified process samples and a complete capture
of a single response. No network, lease operation or recovery decision.
"""
import json
import math
import secrets
from threading import Lock

from lease_resource_evidence import _valid_user


def _unique(pairs):
    data = dict(pairs)
    if len(pairs) != len(data):
        raise ValueError("ambiguous response")
    return data


def _matches(raw, expected, model):
    # Narrow profile of the uncompressed HTTP/1.0 lab writer, not a
    # general-purpose HTTP parser. Parse the bounded capture only once.
    if type(raw) is not bytes or len(raw) > 8192:
        return False
    headers, sep, body = raw.partition(b"\r\n\r\n")
    lines = headers.split(b"\r\n")
    if not sep or not 1 <= len(body) <= 4096 or lines[0] != b"HTTP/1.0 200 OK":
        return False
    fields = {}
    for line in lines[1:]:
        key, delim, val = line.partition(b": ")
        key = key.lower()
        if (not delim or key in fields or key not in
                (b"date", b"server", b"content-length", b"content-type")
                or not val or not val.isascii() or not val.decode("ascii").isprintable()):
            return False
        fields[key] = val
    if (fields.get(b"content-length") != str(len(body)).encode()
            or fields.get(b"content-type", b"").lower() != b"application/json; charset=utf-8"):
        return False

    try:
        data = json.loads(body.decode("utf-8"), object_pairs_hook=_unique)
    except (ValueError, RecursionError):
        return False
    if type(data) is not dict:
        return False
    if data.keys() != {"status", "text", "role", "model", "seconds",
                       "eval_count", "production_dispatch"}:
        return False
    elapsed = data["seconds"]
    count = data["eval_count"]
    return (data["status"] == "completed" and data["role"] == "coding"
            and data["model"] == model and data["text"] == expected
            and data["production_dispatch"] is False
            and type(count) is int and 1 <= count <= 64
            and (type(elapsed) is int or (type(elapsed) is float and math.isfinite(elapsed)))
            and 0 <= elapsed <= 3600)


def _confirm(previous, before, after, raw, expected, model):
    return (all(_valid_user(u) for u in (previous, before, after))
            and before.start_filetime > previous.start_filetime and before == after
            and type(expected) is str and bool(expected.strip())
            and _matches(raw, expected, model))


class ChatProbe:
    """One fresh challenge per attempted read. Never log the prompt or raw bytes."""
    def __init__(self, previous, before, model):
        if (not _valid_user(previous) or not _valid_user(before)
                or before.start_filetime <= previous.start_filetime
                or type(model) is not str or not model.strip()):
            raise ValueError("unverified probe context")
        self._previous = previous
        self._before = before
        self._model = model
        self._lock = Lock()
        self._issued = False
        self._expected = secrets.token_hex(16)

    def request(self):
        with self._lock:
            if self._expected is None or self._issued:
                raise RuntimeError("challenge unavailable")
            self._issued = True
            return dict(role="coding", max_tokens=64,
                        prompt="Devolve apenas esta sequência exata, sem espaços adicionais. "
                               + self._expected)

    def confirm(self, after, raw):
        with self._lock:
            expected, self._expected = self._expected, None
        return (expected is not None and self._issued
                and _confirm(self._previous, self._before, after, raw, expected, self._model))
