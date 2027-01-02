"""Experimental, evaluation-only contrastive V45 transfer selection.

The caller supplies verified synthetic scope keys. No training or model loading.
Never admit the resulting frozen rows to training, retrieval, or practice.
"""
from collections import Counter, defaultdict
from itertools import combinations
import random


def choose_groups(universe, excluded, seed):
    """Cover every target with entirely unseen target/menu keys."""
    universe = tuple(sorted(set(universe)))
    if len(universe) < 4:
        raise ValueError("insufficient instructions")
    excluded = set(excluded)
    pools = [g for g in combinations(universe, 4)
             if all((t, g) not in excluded for t in g)]
    random.Random(seed).shuffle(pools)
    missing = set(universe)
    groups = []
    while missing:
        if not pools:
            raise ValueError("no independent coverage")
        group = max(pools, key=lambda g: len(missing.intersection(g)))
        if not missing.intersection(group):
            raise ValueError("no independent coverage")
        groups.append(group)
        missing.difference_update(group)
        pools.remove(group)
    return groups


def contrasts(groups):
    """Every ordered menu has all four targets, one at each position."""
    for group in groups:
        for i in range(4):
            options = group[i:] + group[:i]
            for t in options:
                yield t, options, options.index(t) + 1


def validate(rows, universe, excluded):
    universe, excluded = set(universe), set(excluded)
    group_orders = defaultdict(set)
    observed = set()
    for target, options, answer in rows:
        group = tuple(sorted(options))
        if (len(options) != 4 or len(set(options)) != 4
                or not set(options) <= universe or target not in options
                or type(answer) is not int or answer != options.index(target) + 1
                or (target, group) in excluded or (target, options) in observed):
            raise ValueError("invalid or contaminated pair")
        observed.add((target, options))
        group_orders[group].add((target, options))
    coverage = set()
    for g, pairs in group_orders.items():
        required = {(t, g[i:] + g[:i]) for i in range(4) for t in g}
        if pairs != required:
            raise ValueError("incomplete contrastive group")
        coverage.update(g)
    if coverage != universe:
        raise ValueError("missing target")
    return {"groups": len(group_orders), "cases": len(observed),
            "menu_only_ceiling": len(observed) // 4,
            "target_count": len(coverage)}


def paired_scores(rows, baseline, candidate):
    """Strict complete-answer scoring. Partial result sets cannot be compared."""
    if len(rows) != len(baseline) or len(rows) != len(candidate) or not rows:
        raise ValueError("incomplete pair")
    result = {}
    seen = set()
    for row, b, c in zip(rows, baseline, candidate):
        rid = row["id"]
        if rid in seen or b["id"] != rid or c["id"] != rid:
            raise ValueError("pair identity mismatch")
        seen.add(rid)
        family = row["family"]
        if family not in ("translate", "execute"):
            raise ValueError("unknown family")
        r = result.setdefault(family, Counter(total=0, baseline=0, candidate=0,
                 gains=0, regressions=0, baseline_incomplete=0, candidate_incomplete=0))
        def score(out):
            if type(out.get("complete")) is not bool:
                raise ValueError("completion flag missing")
            return (out["complete"] and isinstance(out.get("text"), str)
                    and out["text"].strip() == row["answer"])
        a, z = score(b), score(c)
        r.update(total=1, baseline=int(a), candidate=int(z),
                 gains=int(not a and z), regressions=int(a and not z),
                 baseline_incomplete=int(not b["complete"]),
                 candidate_incomplete=int(not c["complete"]))
    return {f: dict(v) for f, v in result.items()}
