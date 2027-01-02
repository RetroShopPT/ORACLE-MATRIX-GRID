"""Experimental V45 multiple-choice shortcut audit (no model, training or promotion).

A menu consists of four distinct ARM instructions. A correct target is an
instruction, not its position. The target must vary independently of the
distractor set and of the order. The design below is a diagnostic challenge,
not a cleared holdout; incomplete ancestry must still block model admission.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import combinations


@dataclass(frozen=True)
class Case:
    target: str
    options: tuple[str, ...]
    answer: int

    def __post_init__(self):
        if (len(self.options) != 4 or len(set(self.options)) != 4
                or self.target not in self.options
                or type(self.answer) is not int
                or self.answer != self.options.index(self.target) + 1):
            raise ValueError("invalid menu or label")

    @property
    def coarse(self):
        return self.target, tuple(sorted(self.options))


def fit_menu_only(training):
    """Learn a menu-only shortcut, abstaining for ambiguous or unknown sets."""
    labels = defaultdict(set)
    for case in training:
        labels[tuple(sorted(case.options))].add(case.target)
    return {key: next(iter(targets)) for key, targets in labels.items()
            if len(targets) == 1}


def menu_only_score(model, cases):
    correct = answered = 0
    for case in cases:
        target = model.get(tuple(sorted(case.options)))
        if target is not None:
            answered += 1
            correct += target == case.target
    return dict(correct=correct, answered=answered, total=len(cases))


def menu_only_ceiling(cases):
    """Even an oracle knowing every label cannot exceed this without the opcode.

    Allow it to exploit the exact ordered menu (including the answer position).
    This is an empirical upper bound, not a measured model score.
    """
    labels = defaultdict(Counter)
    for case in cases:
        labels[case.options][case.answer] += 1
    return sum(max(counts.values()) for counts in labels.values()), len(cases)


def contrastive_design(instructions, excluded, min_per_target=2):
    """Generate rotations of four-option groups with all four targets.

    Reject groups if ANY target/menu pair overlaps excluded known cases.
    Deterministic greedy coverage, not a random split. No prompt or label is
    persisted; caller must separately freeze and clear actual evaluation data.
    """
    universe = tuple(sorted(set(instructions)))
    if len(universe) < 4 or type(min_per_target) is not int or min_per_target < 1:
        raise ValueError("invalid universe or coverage")
    excluded = set(excluded)
    pools = [m for m in combinations(universe, 4)
             if all((t, m) not in excluded for t in m)]
    counts = Counter()
    groups = []
    while any(counts[t] < min_per_target for t in universe):
        if not pools:
            raise ValueError("insufficient disjoint groups")
        ranking = lambda m: sum(counts[t] < min_per_target for t in m)
        group = max(pools, key=ranking)
        if ranking(group) == 0:
            raise ValueError("insufficient disjoint coverage")
        pools.remove(group)
        groups.append(group)
        counts.update(group)
    cases = []
    for group in groups:
        for i in range(4):
            order = group[i:] + group[:i]
            cases.extend(Case(t, order, order.index(t)+1) for t in group)
    validate_design(cases, universe, excluded, min_per_target)
    return cases


def validate_design(cases, instructions, excluded, min_per_target=2):
    """Fail closed on missing variants, duplicates, imbalance and overlap."""
    expected = set(instructions)
    excluded = set(excluded)
    by_group = defaultdict(set)
    seen = set()
    for c in cases:
        key = (c.target, c.options)
        if (key in seen or c.coarse in excluded
                or not set(c.options) <= expected):
            raise ValueError("duplicate, overlap or unknown instruction")
        seen.add(key)
        by_group[tuple(sorted(c.options))].add(key)
    coverage = Counter()
    for group, variants in by_group.items():
        required = {(target, group[i:]+group[:i])
                    for i in range(4) for target in group}
        if variants != required:
            raise ValueError("incomplete or noncanonical contrastive group")
        coverage.update(group)
    if any(coverage[t] < min_per_target for t in expected):
        raise ValueError("insufficient contrastive coverage")
    if len(cases) != 4 * menu_only_ceiling(cases)[0]:
        raise ValueError("menu-only imbalance")
    return dict(groups=len(by_group), cases=len(cases),
                min_groups_per_target=min(coverage.values()))
