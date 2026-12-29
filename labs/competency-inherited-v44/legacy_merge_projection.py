"""Offline v42 four-bit replacement projection; not an admission API."""
from collections import Counter
import re

FAMILY = ("m68k", "replace-nibble-u32")
DEC = r"(0|[1-9][0-9]{0,9})"
GRAMMAR = re.compile(
    r"M68K: Replace bits " + DEC + r"\.\." + DEC + r" of " + DEC
    + r" with low nibble of " + DEC + r" \(LSB=0\)\.", re.ASCII
)

def parse(row):
    if not isinstance(row, dict) or row.get("domain") != "m68k" or row.get("family") != "merge":
        return None
    prompt = row.get("prompt")
    if not isinstance(prompt, str) or len(prompt) > 160:
        return None
    m = GRAMMAR.fullmatch(prompt)
    if not m:
        return None
    hi, lo, x, b = map(int, m.groups())
    if not (0 <= lo <= 28 and hi == lo + 3 and x < 2**32 and b < 2**32):
        return None
    return x, b, lo

def expected(x, b, lo):
    return (x & ~(15 << lo)) | ((b & 15) << lo)

def projection(row):
    p = parse(row)
    if p is None:
        return None
    x,b,lo = p
    if type(row.get("answer")) is not str or row["answer"] != str(expected(*p)):
        return None
    return FAMILY + (lo, x & ~(15 << lo), b & 15)

def audit(rows, baseline, independent):
    """Same rows; preserve baseline, classify only with independent witness."""
    counts = Counter(rows=0, baseline_known=0, candidate_known=0,
                     classified=0, labels_rejected=0, grammar_rejected=0,
                     reference_checked=0, reference_mismatch=0)
    pairs, keys = [], set()
    for row in rows:
        counts["rows"] += 1
        if baseline(row) is not None:
            counts["baseline_known"] += 1
            counts["candidate_known"] += 1
            continue
        if row.get("domain") != "m68k" or row.get("family") != "merge":
            continue
        p = parse(row)
        if p is None:
            counts["grammar_rejected"] += 1
            continue
        key = projection(row)
        if key is None:
            counts["labels_rejected"] += 1
            continue
        pairs.append(p)
        keys.add(key)
    observed = list(independent(pairs)) if pairs else []
    if len(observed) != len(pairs):
        raise ValueError("independent result cardinality")
    counts["reference_checked"] = len(pairs)
    counts["reference_mismatch"] = sum(type(y) is not int or y != expected(*p)
                                       for p,y in zip(pairs,observed))
    if counts["reference_mismatch"] == 0:
        counts["classified"] = len(pairs)
        counts["candidate_known"] += len(pairs)
    else:
        keys.clear()
    return dict(counts, baseline_unknown=counts["rows"]-counts["baseline_known"],
                candidate_unknown=counts["rows"]-counts["candidate_known"],
                distinct_merge_keys=len(keys), evaluation_admitted=False,
                training=False, promoted=False)
