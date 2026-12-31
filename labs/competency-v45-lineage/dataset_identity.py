"""Offline cross-check for the original specialist dataset v1 only.

Supply independently pinned file and ordered-record hashes. No file access,
admission decision, training, or inference. Only aggregate evidence leaves.
"""
import hashlib
import json
import re
from collections import Counter

DOMAINS = ("c", "m68k", "arm64")
FAMILIES = ("arithmetic", "bits", "sequence", "control")
QUOTAS = {"train": 240, "validation": 30, "test": 30}
FIELDS = {"id", "domain", "family", "split", "prompt", "answer", "operands"}
SIZE = len(DOMAINS) * len(FAMILIES) * sum(QUOTAS.values())


def _unique(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("duplicate key")
    return result


def _check(row):
    if (type(row) is not dict or set(row) != FIELDS
            or any(type(row[k]) is not str or not row[k].strip()
                   for k in FIELDS - {"operands"})):
        raise ValueError("invalid row")
    d, f, split = row["domain"], row["family"], row["split"]
    if d not in DOMAINS or f not in FAMILIES or split not in QUOTAS:
        raise ValueError("unknown group")
    pair = row["operands"]
    if (type(pair) is not list or len(pair) != 2 or
            any(type(n) is not int or not 0 <= n < 65536 for n in pair)):
        raise ValueError("invalid operands")
    a, b = pair
    if f == "arithmetic":
        expected = a*b % 65536 if d == "c" else a+b
    elif f == "bits":
        expected = (a ^ b) % 256
    elif f == "sequence":
        expected = 4*a + (6*b if d == "c" else b)
    else:
        expected = abs(a-b) if d == "c" else max(a, b)
    if row["answer"] != str(expected):
        raise ValueError("wrong numeric label")
    return d, f, split


def reconcile(payload, *, file_sha256, ordered_sha256):
    """Raise on any mismatch. Never substitute one digest for another."""
    for pin in (file_sha256, ordered_sha256):
        if type(pin) is not str or not re.fullmatch("[0-9a-f]{64}", pin):
            raise ValueError("invalid pin")
    if type(payload) is not bytes or not 0 < len(payload) <= 4_000_000:
        raise ValueError("invalid payload")
    if hashlib.sha256(payload).hexdigest() != file_sha256:
        raise ValueError("file mismatch")
    if payload.count(b"\n") != SIZE or not payload.endswith(b"\n"):
        raise ValueError("unexpected record count or termination")
    rows, ids, prompts, counts = [], set(), set(), Counter()
    for line in payload.split(b"\n")[:-1]:
        if len(line) > 1024:
            raise ValueError("row too long")
        try:
            row = json.loads(line.decode("utf-8"), object_pairs_hook=_unique)
        except (ValueError, RecursionError):
            raise ValueError("invalid JSON row") from None
        counts[_check(row)] += 1
        ids.add(row["id"])
        prompts.add(row["prompt"])
        rows.append(row)
    if len(ids) != SIZE or len(prompts) != SIZE:
        raise ValueError("duplicate records")
    if any(counts[d, f, s] != n for d in DOMAINS for f in FAMILIES
           for s, n in QUOTAS.items()):
        raise ValueError("split mismatch")
    packed = json.dumps(rows, sort_keys=True, ensure_ascii=True,
                        separators=(",", ":"), allow_nan=False).encode("ascii")
    if hashlib.sha256(packed).hexdigest() != ordered_sha256:
        raise ValueError("ordered records mismatch")
    return dict(file_sha256=file_sha256, ordered_sha256=ordered_sha256,
                rows=len(rows), splits=dict(Counter(r["split"] for r in rows)),
                scope="specialist-v1", identity_verified=True, clearance=False)
