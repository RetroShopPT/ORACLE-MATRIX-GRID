"""Offline UBFIZ W audit. No assignment, admission, or model calls."""
from collections import Counter
import re

SPLITS = ("train", "validation", "test")
NUM = r"(0|[1-9][0-9]{0,9})"
NATIVE = re.compile(
    rf"ARM64: W0={NUM}\. UBFIZ W1,W0,#{NUM},#{NUM}\. Unsigned W1\?", re.ASCII)
PRACTICE = re.compile(
    rf"W0={NUM}, W1={NUM}\. BFI W0,W1,#0,#(8|16)\. Unsigned W0\?",
    re.ASCII | re.IGNORECASE)


def parse(row):
    if (not isinstance(row, dict) or row.get("domain") != "arm64"
            or row.get("family") != "arm64_native"):
        return None
    prompt = row.get("prompt")
    match = NATIVE.fullmatch(prompt) if type(prompt) is str and len(prompt) <= 120 else None
    if not match:
        return None
    x, lo, width = map(int, match.groups())
    if x < 2**32 and lo < 32 and 1 <= width <= 32-lo:
        return x, lo, width
    return None


def _key(x, lo, width):
    return "arm64", "ubfiz-w32", lo, width, x & ((1 << width) - 1)


def projection(row):
    case = parse(row)
    if case is None:
        return None
    key = _key(*case)
    if type(row.get("answer")) is not str or row["answer"] != str(key[-1] << case[1]):
        return None
    return key


def practice_alias(row):
    """Only for the scalar result question, never whole-register-file equivalence."""
    if not isinstance(row, dict) or row.get("domain", "arm64") != "arm64":
        return None
    prompt = row.get("prompt")
    m = PRACTICE.fullmatch(prompt) if type(prompt) is str and len(prompt) <= 120 else None
    if not m:
        return None
    dest, src, width = map(int, m.groups())
    # BFI retains all other bits. They must already be zero.
    if dest >= 1 << width or src >= 2**32:
        return None
    key = _key(src, 0, width)
    if type(row.get("answer")) is str and row["answer"] == str(key[-1]):
        return key
    return None


def _overlap(groups):
    train, validation, test = (groups[s] for s in SPLITS)
    seen = train.keys() | validation.keys()
    return dict(distinct=len(seen | test.keys()),
                validation_rows_in_train=sum(n for k, n in validation.items() if k in train),
                test_rows_in_train=sum(n for k, n in test.items() if k in train),
                test_rows_in_prior=sum(n for k, n in test.items() if k in seen),
                test_keys_in_prior=len(test.keys() & seen),
                test_keys_exclusive=len(test.keys() - seen))


def audit(rows, baseline, independent, *, practice=()):
    """Combine fixed banks by declared split. Unknown families remain unknown."""
    raw = {s: Counter() for s in SPLITS}
    effective = {s: Counter() for s in SPLITS}
    total = known = added = 0
    cases = []
    for row in rows:
        if not isinstance(row, dict) or row.get("domain") != "arm64" or row.get("split") not in SPLITS:
            raise ValueError("invalid arm64 bank")
        total += 1
        supported = baseline(row) is not None
        known += supported
        if row.get("family") != "arm64_native":
            continue
        key = projection(row)
        if key is None:
            raise ValueError(f"unverified native row {total}")
        case = parse(row)
        cases.append(case)
        added += not supported
        raw[row["split"]][case] += 1
        effective[row["split"]][key] += 1
    if not cases:
        raise ValueError("no native rows")
    observed = list(independent(tuple(cases)))
    if len(observed) != len(cases):
        raise ValueError("independent cardinality")
    for i, ((x, lo, width), value) in enumerate(zip(cases, observed)):
        if type(value) is not int or value != (x % (1 << width)) << lo:
            raise ValueError(f"independent mismatch at native index {i}")
    aliases = Counter(map(practice_alias, practice))
    unprojected = aliases.pop(None, 0)
    return dict(rows=total, baseline_known=known, candidate_known=known+added,
                remaining_unknown=total-known-added, independently_checked=len(cases),
                native_by_split={s: sum(c.values()) for s, c in raw.items()},
                exact=_overlap(raw), effective=_overlap(effective),
                practice_unprojected=unprojected, practice_aliases=sum(aliases.values()),
                practice_hit_rows={s: sum(aliases[k] for k in c) for s, c in effective.items()},
                evaluation_admitted=False, training=False, full_corpus_clearance=False)
