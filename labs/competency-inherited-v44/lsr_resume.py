"""One ordered block per call. Caller owns admission and atomic publication."""
import re
from lsr_pairs import carry, digest, require

FIELDS = ("total", "baseline", "candidate", "exact_before", "exact_after",
          "gains", "regressions")


def plan(xs, *, ordered, report, weights, config, revision, method, width=20):
    for pin in (ordered, report, weights, config, method):
        require(isinstance(pin, str) and re.fullmatch("[0-9a-f]{64}", pin))
    require(isinstance(revision, str) and re.fullmatch("[0-9a-f]{40}", revision))
    require(type(width) is int and width > 0 and 600 % width == 0)
    require(len(xs) == 600 and digest(xs) == ordered)
    for x in xs:
        carry(x)
    members = set(xs)
    require(len({x % 65536 for x in xs}) == 600 and all(x ^ 1 in members for x in xs))
    return dict(schema="lsr-prefix-1", ordered=ordered, report=report, weights=weights,
                config=config, revision=revision, method=method, width=width)


def counts(score, n):
    require(type(score) is dict and score.keys() == set(FIELDS))
    require(all(type(v) is int and 0 <= v <= n for v in score.values()))
    b, c = score["baseline"], score["candidate"]
    g, r = score["gains"], score["regressions"]
    require(score["total"] == n and b + g == c + r and r <= b and b + g <= n)
    require(score["exact_before"] <= b and score["exact_after"] <= c)
    return score


def inspect(xs, spec, records, *, anchor=None):
    """Validate the entire prefix and optionally its independently saved tip."""
    require(len(xs) == 600 and digest(xs) == spec["ordered"])
    width = spec["width"]
    require(type(width) is int and width > 0 and 600 % width == 0)
    tip = digest(spec)
    totals = dict.fromkeys(FIELDS, 0)
    offset = 0
    for row in records:
        require(offset + width <= len(xs))
        expected = dict(previous=tip, start=offset, inputs=digest(xs[offset:offset+width]),
                        score=counts(row["score"], width))
        tip = digest(expected)
        require(type(row.get("start")) is int and row == dict(expected, sha256=tip))
        for k in FIELDS:
            totals[k] += row["score"][k]
        offset += width
    require(anchor is None or anchor == tip)
    return dict(tip=tip, completed=offset, score=totals if offset == len(xs) else None)


def advance(xs, spec, records, evaluate, publish, *, anchor=None):
    """Use a stable input snapshot. Publish only one fully evaluated block."""
    xs = tuple(xs)
    records = tuple(records)
    state = inspect(xs, spec, records, anchor=anchor)
    start = state["completed"]
    if start == len(xs):
        return state
    part = xs[start:start+spec["width"]]
    result = counts(evaluate(part), len(part))
    row = dict(previous=state["tip"], start=start, inputs=digest(part), score=result)
    row["sha256"] = digest(row)
    publish(row)
    return inspect(xs, spec, [*records, row])
