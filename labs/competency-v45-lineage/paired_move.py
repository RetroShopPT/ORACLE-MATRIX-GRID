"""Paired measurement of a single direct answer vs two assisted predictions."""
from collections import Counter
import re

from move_word import parts


def prompts(x, y):
    parts(x, y)
    prefix = ("NEO68000 MOVE.W D1,D0 (D0=w0, D1=w1). Ignore flags. "
              f"w0={x}, w1={y}. After bfi w0,w1,#0,#16 ")
    return (prefix + "unsigned w0?",
            prefix + "what is the unsigned upper 16-bit word of w0 (w0 >> 16)?",
            prefix + "what is the unsigned lower 16-bit word of w0 (w0 & 65535)?")


def unsigned(text, width):
    if type(text) is str and re.fullmatch(r"[0-9]{1,10}", text.strip()):
        n = int(text)
        if n < 1 << width:
            return n
    return None


def predict(x, y, outputs):
    """Keep only bounded integers. Invalid output is a miss, never truncated."""
    parts(x, y)
    direct, high, low = outputs
    return (x, y, unsigned(direct, 32), unsigned(high, 16), unsigned(low, 16))


def score(cases, records):
    """Reject missing, repeated or reordered inputs. Retain all invalid answers."""
    cases = tuple(cases)
    if not cases or len(set(cases)) != len(cases):
        raise ValueError("empty or duplicated cases")
    totals = Counter(dict.fromkeys(("n", "direct", "assisted", "preserve", "insert",
                                   "wins", "losses", "direct_invalid", "assisted_invalid"), 0))
    first = {"direct": Counter(), "assisted": Counter()}
    for case, (x, y, direct, high, low) in zip(cases, records, strict=True):
        if (x, y) != case:
            raise ValueError("input drift")
        for value, width in ((direct, 32), (high, 16), (low, 16)):
            if value is not None and (type(value) is not int or not 0 <= value < 1 << width):
                raise ValueError("invalid typed prediction")
        h, l = parts(x, y)
        assisted = None if high is None or low is None else high * 65536 + low
        totals["n"] += 1
        totals["preserve"] += high == h
        totals["insert"] += low == l
        for mode, value in (("direct", direct), ("assisted", assisted)):
            if value is None:
                totals[mode + "_invalid"] += 1
                first[mode]["invalid"] += 1
            elif value // 65536 != h:
                first[mode]["preserve"] += 1
            elif value % 65536 != l:
                first[mode]["insert"] += 1
            else:
                totals[mode] += 1
        expected = (x & 0xffff0000) | (y & 0xffff)
        totals["wins"] += assisted == expected and direct != expected
        totals["losses"] += direct == expected and assisted != expected
    return dict(totals, first={k: dict(v) for k, v in first.items()})


def unchanged_errors(cases, records):
    """Distinguish a wrong unchanged destination from a legitimate no-op."""
    records = tuple(records)
    score(cases, records)
    changed_required = copied_wrong = copied_correct = 0
    for x, y, direct, _, _ in records:
        if (x ^ y) & 0xffff:
            changed_required += 1
            copied_wrong += direct == x
        else:
            copied_correct += direct == x
    return dict(changed_required=changed_required, unchanged_wrong=copied_wrong,
                unchanged_correct=copied_correct)
