"""Offline v44 word scoring for a predeclared decimal response contract."""
import re

from ext_steps import grade
from lineage_panel import require

_INTEGER = re.compile(r"0|-?[1-9][0-9]{0,9}")


def score(x, reference, mode, text):
    """Return (exact terminal word, first mismatch or format).

    Check evidence before handling a malformed response. The caller must
    independently verify transport, completeness, pairing and provenance.
    """
    require(type(mode) is str and mode in ("direct", "steps"))
    grade(x, reference, (reference,))
    if type(text) is not str or len(text) > 47:
        return False, "format"
    fields = text.split(" ")
    if len(fields) != (1 if mode == "direct" else 4):
        return False, "format"
    if not all(_INTEGER.fullmatch(field) for field in fields):
        return False, "format"
    return grade(x, reference, tuple(map(int, fields)))
