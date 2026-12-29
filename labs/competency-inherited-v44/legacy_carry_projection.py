"""Offline v42 carry-in projection, diagnostic only (no admission API)."""
from collections import Counter
import re

FAMILY16 = ("m68k", "carry16-in1")
GRAMMAR = re.compile(
    r"M68K: Add low 16 bits of (0|[1-9][0-9]{0,9}) and "
    r"(0|[1-9][0-9]{0,9}) with carry-in 1\. Return carry-out\.",
    flags=re.ASCII,
)

def parse(row):
    """Recognize only the reviewed v42 family, not a general solver."""
    if not isinstance(row, dict) or row.get("domain") != "m68k" or row.get("family") != "carry":
        return None
    prompt = row.get("prompt")
    if not isinstance(prompt, str) or len(prompt) > 160:
        return None
    m = GRAMMAR.fullmatch(prompt)
    if not m:
        return None
    x, y = map(int, m.groups())
    if x >= 2**32 or y >= 2**32:
        return None
    return x & 65535, y & 65535

def projection(row):
    """Separate 16-bit, carry-in-1 identity; never equate to ADD.B C."""
    pair = parse(row)
    if pair is None:
        return None
    a, b = pair
    answer = row.get("answer")
    if type(answer) is not str or answer != str((a + b + 1) >> 16):
        return None
    return FAMILY16 + (min(a,b), max(a,b))

def audit(rows, baseline, independent):
    """Compare the same rows; require independent executable label agreement.

    The reference accepts a sequence of low-word pairs and returns integer
    carry values in order. Never return individual prompts, keys or answers.
    A low-byte pair overlap is only a conservative transfer-risk diagnostic,
    NOT proof of semantic equality, training exposure or holdout clearance.
    """
    counts = Counter(rows=0, baseline_known=0, candidate_known=0,
                     classified=0, labels_rejected=0, grammar_rejected=0,
                     reference_mismatch=0, reference_checked=0)
    pairs, keys, byte_pairs = [], set(), set()
    for row in rows:
        counts["rows"] += 1
        if baseline(row) is not None:
            counts["baseline_known"] += 1
            counts["candidate_known"] += 1
            continue
        if row.get("domain") != "m68k" or row.get("family") != "carry":
            continue
        p = parse(row)
        if p is None:
            counts["grammar_rejected"] += 1
            continue
        k = projection(row)
        if k is None:
            counts["labels_rejected"] += 1
            continue
        pairs.append(p)
        keys.add(k)
        byte_pairs.add(tuple(sorted((p[0] & 255,p[1] & 255))))
    observed = list(independent(pairs)) if pairs else []
    if len(observed) != len(pairs):
        raise ValueError("independent result cardinality")
    counts["reference_checked"] = len(pairs)
    counts["reference_mismatch"] = sum(
        type(c) is not int or c != ((a+b+1)>>16)
        for (a,b),c in zip(pairs, observed)
    )
    if counts["reference_mismatch"] == 0:
        counts["classified"] = len(pairs)
        counts["candidate_known"] += len(pairs)
    else:
        keys.clear()
        byte_pairs.clear()
    return dict(counts, baseline_unknown=counts["rows"]-counts["baseline_known"],
                candidate_unknown=counts["rows"]-counts["candidate_known"],
                distinct_carry16_keys=len(keys),
                potential_byte_pair_overlap=len(byte_pairs),
                evaluation_admitted=False, training=False, promoted=False)
