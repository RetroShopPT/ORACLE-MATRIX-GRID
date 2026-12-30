"""Read-only, bounded triage for EXT.L / SXTH exposure in synthetic prompts.

A mention warrants review, even in a distractor. Neither a match nor the
absence of matches establishes semantic overlap or training clearance.
"""
import hashlib
import json
import re
from collections import Counter

_FLAGS = re.I | re.ASCII
_LITERAL = re.compile(r"EXT\.L|SXTH", _FLAGS)
_REG = r"w(?:[12]?[0-9]|30|zr)"
_ALIAS = re.compile(
    rf"\b(sbfm|sbfx)\s+{_REG}\s*,\s*{_REG}\s*,"
    r"\s*#?(?:0|0x0+)\s*,\s*#?(15|16|0x0*f|0x0*10)"
    r"(?=\s*(?:$|[.?!;)]|//|\n))", _FLAGS)
_PIN = re.compile("[0-9a-f]{64}")


def mentions(prompt):
    """Preserve literal hits. Add simple W-register aliases with constant operands."""
    if type(prompt) is not str or not 1 <= len(prompt) <= 1024:
        raise ValueError("invalid prompt")
    if _LITERAL.search(prompt):
        return True
    for op, immediate in _ALIAS.findall(prompt):
        if int(immediate, 0) == (15 if op.lower() == "sbfm" else 16):
            return True
    return False


def _unique(pairs):
    row = dict(pairs)
    if len(row) != len(pairs):
        raise ValueError("duplicate key")
    return row


def audit_replay(raw, *, expected_sha256, expected_rows):
    """Verify exact regenerated JSONL bytes against an independent prior pin.

    The caller supplies a trusted generator and freezes the source revision.
    Only prompt fields are scanned. No files are read or written here.
    """
    if (type(raw) is not bytes or not 1 <= len(raw) <= 32 * 1024**2
            or type(expected_rows) is not int or not 1 <= expected_rows <= 100000
            or type(expected_sha256) is not str or not _PIN.fullmatch(expected_sha256)
            or hashlib.sha256(raw).hexdigest() != expected_sha256):
        raise ValueError("invalid replay or fingerprint")
    if not raw.endswith(b"\n") or raw.count(b"\n") != expected_rows:
        raise ValueError("incomplete replay")
    counts = Counter()
    for line in raw.split(b"\n")[:-1]:
        if not 1 <= len(line) <= 4096:
            raise ValueError("invalid row size")
        row = json.loads(line.decode("utf8"), object_pairs_hook=_unique)
        if type(row) is not dict:
            raise ValueError("expected record")
        prompt = row.get("prompt")
        if mentions(prompt):
            counts["literal" if _LITERAL.search(prompt) else "additional"] += 1
    return dict(rows=expected_rows, literal=counts["literal"],
                additional=counts["additional"], clearance=False)
