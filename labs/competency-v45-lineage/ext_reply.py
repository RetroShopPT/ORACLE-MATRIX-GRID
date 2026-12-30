"""Diagnostic for one synthetic EXT.L / SXTH reply, downstream of transport.

The caller verifies HTTP, completion, role and model separately. Never issue
a request or persist text here. Labels describe observable differences only.
"""
import re

from v45_semantic_audit import execution

_TAG = re.compile(r"RX[0-9A-F]{6}")
_RESULT = re.compile(r"[0-9A-F]{8}")


def classify(d0, tag, text):
    """Preserve stripped exact equality for bounded replies. No partial credit."""
    if type(d0) is not int or not 0 <= d0 < 2**32:
        raise ValueError("invalid input register")
    if type(tag) is not str or not _TAG.fullmatch(tag):
        raise ValueError("invalid challenge")
    if type(text) is not str or len(text) > 512:
        return "format"
    echoed, _, result = text.strip().partition(" ")
    if echoed != tag:
        return "challenge"
    if not _RESULT.fullmatch(result):
        return "format"
    observed = int(result, 16)
    expected = execution("EXT.L D0", d0, 0)[1]
    difference = observed ^ expected
    if difference & 0xFFFF:
        return "low"
    return "upper" if difference else "exact"
