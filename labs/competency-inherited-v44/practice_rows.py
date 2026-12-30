"""Experimental, read-only reconciliation of two practice packs with pinned keys."""
import hashlib
import json
import re

from carry_sources import checked_snapshot

DOMAINS = ("m68k", "arm64")
GRAMMAR = {
    d: re.compile(rf"{r}0=(0|[1-9][0-9]{{0,9}}), {r}1=(0|[1-9][0-9]{{0,9}})"
                  rf"\. ([A-Za-z0-9.,# ]{{1,32}})\. Unsigned {r}0\?", re.ASCII)
    for d, r in zip(DOMAINS, ("D", "W"))
}
OPERATIONS = (
    ("ADD.L D1,D0", "add w0,w0,w1"),
    ("SUB.L D1,D0", "sub w0,w0,w1"),
    ("AND.L D1,D0", "and w0,w0,w1"),
    ("OR.L D1,D0", "orr w0,w0,w1"),
    ("EOR.L D1,D0", "eor w0,w0,w1"),
    ("SWAP D0", "ror w0,w0,#16"),
    ("MOVE.B D1,D0", "bfi w0,w1,#0,#8"),
    ("MOVE.W D1,D0", "bfi w0,w1,#0,#16"),
    ("EXT.L D0", "sxth w0,w0"),
    ("NOT.L D0", "mvn w0,w0"),
)
MASK = 0xffffffff


def destination(op, x, y):
    """Unsigned 32-bit destination only. No flags, timing or exception claims."""
    if op == 0:
        return (x + y) & MASK
    if op == 1:
        return (x - y) & MASK
    if op == 2:
        return x & y
    if op == 3:
        return x | y
    if op == 4:
        return x ^ y
    if op == 5:
        return ((x & 65535) << 16) | (x >> 16)
    if op in (6, 7):
        mask = 255 if op == 6 else 65535
        return (x & ~mask) | (y & mask)
    if op == 8:
        return (x & 65535) | (0xffff0000 if x & 32768 else 0)
    if op == 9:
        return x ^ MASK
    raise ValueError("unsupported operation")


def _unique(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("duplicate field")
    return result


def _read(raw, domain, expected):
    if (type(raw) is not bytes or len(raw) > 65536 or type(expected) is not str
            or hashlib.sha256(raw).hexdigest() != expected):
        raise ValueError("practice file mismatch")
    try:
        pack = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique)
    except (ValueError, RecursionError):
        raise ValueError("invalid practice JSON") from None
    if (type(pack) is not dict or set(pack) != {
            "domain", "source_scope", "seed", "practice_only", "rows"}
            or pack["domain"] != domain or pack["practice_only"] is not True
            or type(pack["source_scope"]) is not str or not pack["source_scope"]
            or type(pack["seed"]) is not int or type(pack["rows"]) is not list
            or len(pack["rows"]) != 30):
        raise ValueError("invalid practice pack")
    return pack["rows"]


def _project(domain, index, row):
    op, size = divmod(index, 3)
    bits = (8, 16, 32)[size]
    if (type(row) is not dict or set(row) != {"prompt", "answer", "operand_bits"}
            or type(row["operand_bits"]) is not int or row["operand_bits"] != bits
            or type(row["prompt"]) is not str or type(row["answer"]) is not str):
        raise ValueError("invalid practice row")
    match = GRAMMAR[domain].fullmatch(row["prompt"])
    if not match or match[3] != OPERATIONS[op][DOMAINS.index(domain)]:
        raise ValueError("unknown or misplaced practice operation")
    x, y = map(int, match.group(1, 2))
    if max(x, y) >= 1 << bits:
        raise ValueError("operand outside source width")
    if row["answer"] != str(destination(op, x, y)):
        raise ValueError("incorrect destination")
    tag = match[3].lower()
    if op in (6, 7):
        mask = (1 << (8 if op == 6 else 16)) - 1
        if domain == "m68k":
            tag = tag.split()[0] + "-full"
        return domain, tag, x & ~mask, y & mask
    if op == 8:
        return domain, "ext.l-full" if domain == "m68k" else tag, x & 65535
    if op in (5, 9):
        return domain, tag, x
    return domain, tag, x, y


def checked_practice_snapshot(raw, streams, pins, digests):
    """For trusted local callers only. Never log the returned projection keys.

    Pin both files independently. Practice order is M68K then ARM64.
    Other origins retain projection checks only. No admission or writes.
    """
    for mapping in (raw, digests):
        if type(mapping) is not dict or set(mapping) != set(DOMAINS):
            raise ValueError("missing or unexpected practice domain")
    snapshot = checked_snapshot(streams, pins)
    practice = snapshot["practice"]
    if len(practice) != 60:
        raise ValueError("practice count mismatch")
    for start, domain in enumerate(DOMAINS):
        rows = _read(raw[domain], domain, digests[domain])
        for i, row in enumerate(rows):
            if _project(domain, i, row) != practice[start * 30 + i]:
                raise ValueError("practice projection mismatch")
    return snapshot
