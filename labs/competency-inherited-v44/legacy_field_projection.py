"""Offline v42 inclusive unsigned field extraction; no admission API."""
from collections import Counter
import re

FAMILY = ("m68k", "extract-field-u32")
DEC = r"(0|[1-9][0-9]{0,9})"
GRAMMAR = re.compile(
    r"M68K: Extract bits " + DEC + r"\.\." + DEC + r" inclusive of "
    + DEC + r" \(LSB=0\)\.", re.ASCII
)

def parse(row):
    if not isinstance(row, dict) or row.get("domain") != "m68k" or row.get("family") != "field":
        return None
    prompt = row.get("prompt")
    if not isinstance(prompt, str) or len(prompt) > 160:
        return None
    match = GRAMMAR.fullmatch(prompt)
    if not match:
        return None
    hi, lo, x = map(int, match.groups())
    if not (0 <= lo <= hi < 32 and x < 2**32):
        return None
    return x, hi, lo

def expected(x, hi, lo):
    return (x >> lo) & ((1 << (hi-lo+1)) - 1)

def projection(row):
    p = parse(row)
    if p is None:
        return None
    x, hi, lo = p
    value = expected(*p)
    if type(row.get("answer")) is not str or row["answer"] != str(value):
        return None
    # Retain exact position and width: equality of result alone isn't identity.
    return FAMILY + (hi, lo, value)

def audit(rows, baseline, independent):
    """Same rows; preserve baseline, classify only on independent label agreement."""
    counts = Counter(rows=0, baseline_known=0, candidate_known=0,
                     classified=0, labels_rejected=0, grammar_rejected=0,
                     reference_checked=0, reference_mismatch=0)
    cases, keys = [], set()
    for row in rows:
        counts["rows"] += 1
        if baseline(row) is not None:
            counts["baseline_known"] += 1
            counts["candidate_known"] += 1
            continue
        if row.get("domain") != "m68k" or row.get("family") != "field":
            continue
        p = parse(row)
        if p is None:
            counts["grammar_rejected"] += 1
            continue
        key = projection(row)
        if key is None:
            counts["labels_rejected"] += 1
            continue
        cases.append(p)
        keys.add(key)
    observed = list(independent(cases)) if cases else []
    if len(observed) != len(cases):
        raise ValueError("independent result cardinality")
    counts["reference_checked"] = len(cases)
    counts["reference_mismatch"] = sum(type(y) is not int or y != expected(*p)
                                      for p,y in zip(cases,observed))
    if counts["reference_mismatch"] == 0:
        counts["classified"] = len(cases)
        counts["candidate_known"] += len(cases)
    else:
        keys.clear()
    return dict(counts, baseline_unknown=counts["rows"]-counts["baseline_known"],
                candidate_unknown=counts["rows"]-counts["candidate_known"],
                distinct_field_keys=len(keys), evaluation_admitted=False,
                training=False, promoted=False)
