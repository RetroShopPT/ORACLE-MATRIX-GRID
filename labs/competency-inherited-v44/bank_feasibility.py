"""Read-only holdout feasibility diagnostic for the v44 M68K grammar.

The prospective curriculum bank is not the same as actual adapter exposure.
No rows, operands, seeds or answers are emitted. Never changes a gate, selects
an alternative quota, admits a holdout, or performs inference.
"""
from collections import Counter

FAMILIES = tuple(range(10))
# Under the reviewed v44 operand_key grammar these operations depend on a
# single projected byte (including full byte for TST.B, not just its sign).
BYTE_FAMILIES = {3: 0, 4: 0, 7: 24, 8: 0}


def _key(row, operand_key):
    key = operand_key(row)
    if key is None:
        raise ValueError("unrecognized projection")
    return key


def byte_universes(question, operand_key):
    """Enumerate the complete declared byte projection domains.

    Cross-check several independent high/low-field variants and source
    operands. The completeness claim applies only to the reviewed grammar,
    not an arbitrary semantic parser or a different curriculum revision.
    """
    result = {}
    for family, shift in BYTE_FAMILIES.items():
        mask = 255 << shift
        other = 0xFFFFFFFF ^ mask
        keys = set()
        for value in range(256):
            x = value << shift
            key = _key(question(family, x, 0), operand_key)
            for variant, y in ((other, 0xFFFFFFFF),
                               (0xA5A5A5A5 & other, 0x12345678)):
                if _key(question(family, x | variant, y), operand_key) != key:
                    raise ValueError("byte projection invariant changed")
            keys.add(key)
        if len(keys) != 256:
            raise ValueError("byte projection cardinality changed")
        result[family] = keys
    return result


def assess_bank_quota(question, operand_key, baseline_rows, baseline_cases,
                      bank_rows, quota=2):
    """Audit the existing baseline and a stricter prospective-bank condition.

    An upper bound smaller than the unchanged quota proves infeasibility for
    that family, even before additional lineage/practice/prior exclusions.
    A non-exhausted family is not automatically feasible. No replacement set
    is returned: changing the family mix would change the benchmark contract.
    """
    if type(quota) is not int or quota <= 0:
        raise ValueError("invalid quota")
    if len(baseline_rows) != len(baseline_cases) or len(baseline_rows) != len(FAMILIES) * quota:
        raise ValueError("baseline size mismatch")
    family_counts = Counter()
    keys = set()
    prompts = set()
    baseline = []
    for row, case in zip(baseline_rows, baseline_cases):
        if (not isinstance(case, (list, tuple)) or len(case) != 3
                or any(type(v) is not int for v in case)
                or case[0] not in FAMILIES
                or any(not 0 <= v < 2**32 for v in case[1:])):
            raise ValueError("invalid case")
        family, x, y = case
        expected = question(family, x, y)
        if any(row.get(k) != expected.get(k) for k in ("prompt", "answer")):
            raise ValueError("baseline row/case mismatch")
        key = _key(row, operand_key)
        prompt = row["prompt"]
        if key in keys or prompt in prompts:
            raise ValueError("duplicate baseline case")
        keys.add(key)
        prompts.add(prompt)
        baseline.append((family, prompt, key))
        family_counts[family] += 1
    if any(family_counts[f] != quota for f in FAMILIES):
        raise ValueError("baseline family quota mismatch")

    bank_exact, bank_keys = set(), set()
    bank_count = 0
    for row in bank_rows:
        bank_exact.add(row["prompt"])
        bank_keys.add(_key(row, operand_key))
        bank_count += 1
    if not bank_count:
        raise ValueError("empty bank")
    universe = byte_universes(question, operand_key)
    by_family = {}
    for f in FAMILIES:
        entries = [(p, k) for op, p, k in baseline if op == f]
        exact_hits = sum(p in bank_exact for p, _ in entries)
        projected_hits = sum(k in bank_keys for _, k in entries)
        upper = None
        covered = None
        if f in universe:
            covered = len(universe[f] & bank_keys)
            upper = len(universe[f]) - covered
        by_family[str(f)] = {
            "baseline_rows": len(entries),
            "baseline_exact_hits": exact_hits,
            "baseline_projected_hits": projected_hits,
            "declared_finite_keys": 256 if f in universe else None,
            "covered_finite_keys": covered,
            "remaining_upper_bound": upper,
            "quota_proven_impossible": upper is not None and upper < quota,
        }
    impossible = [int(f) for f, m in by_family.items() if m["quota_proven_impossible"]]
    projected_hits = sum(m["baseline_projected_hits"] for m in by_family.values())
    exact_hits = sum(m["baseline_exact_hits"] for m in by_family.values())
    return {
        "bank_presentations": bank_count,
        "bank_distinct_text": len(bank_exact),
        "bank_distinct_projected": len(bank_keys),
        "baseline_rows": len(baseline),
        "baseline_exact_hits": exact_hits,
        "baseline_projected_hits": projected_hits,
        "quota_per_family": quota,
        "families": by_family,
        "impossible_families": impossible,
        "strict_status": ("quota_proven_impossible" if impossible else
                          "requires_separate_disjoint_selection" if projected_hits or exact_hits
                          else "baseline_no_bank_hits_only"),
        "evaluation_admitted": False,
        "training": False,
        "promoted": False,
    }
