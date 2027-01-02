"""Experimental discrimination of the ten v45 integer operations only."""
from itertools import combinations
from v45_semantic_audit import MASK, OPS, execution

NAMES = tuple(OPS)
WITNESS = (0x8123fedc, 0x7654ba98)


def signature(x, y):
    if any(type(n) is not int or not 0 <= n <= MASK for n in (x, y)):
        raise ValueError("two uint32 operands required")
    return tuple(execution(op, x, y)[1] for op in NAMES)


def select(options, observations):
    """Match independently supplied w0 observations. Abstain on ties or conflict."""
    if (type(options) is not tuple or len(options) != 4
            or any(type(i) is not int or not 0 <= i < 10 for i in options)
            or len(set(options)) != 4):
        raise ValueError("expected four distinct operation indices")
    if type(observations) is not tuple or not 1 <= len(observations) <= 2:
        raise ValueError("one or two observations required")
    remaining = set(options)
    for row in observations:
        if type(row) is not tuple or len(row) != 3:
            raise ValueError("expected x, y, w0")
        x, y, w = row
        if type(w) is not int or not 0 <= w <= MASK:
            raise ValueError("expected uint32 result")
        values = signature(x, y)
        remaining = {i for i in remaining if values[i] == w}
    return next(iter(remaining)) if len(remaining) == 1 else None


def challenge(excluded):
    """Cover every unused 4-set with four orders and four targets per order."""
    pool = set(combinations(range(10), 4))
    if (type(excluded) is not set or not excluded or not excluded < pool
            or any(type(i) is not int for menu in excluded for i in menu)):
        raise ValueError("invalid or exhausted exclusion set")
    groups = sorted(pool - excluded)
    if set().union(*groups) != set(range(10)):
        raise ValueError("missing operation")
    return [(g[j:] + g[:j], target)
            for g in groups for j in range(4) for target in g]


def measure(cases, reference):
    """Reference may be C results or a previously checked local implementation."""
    zero = reference(0, 0)
    extra = reference(*WITNESS)
    if len(extra) != 10 or len(set(extra)) != 10:
        raise ValueError("invalid witness")
    scores = [[0, 0, 0], [0, 0, 0]]
    for options, target in cases:
        if type(target) is not int or target not in options:
            raise ValueError("unknown target")
        obs = ((0, 0, zero[target]), (*WITNESS, extra[target]))
        for count, totals in enumerate(scores, 1):
            answer = select(options, obs[:count])
            totals[2 if answer is None else int(answer != target)] += 1
    return scores
