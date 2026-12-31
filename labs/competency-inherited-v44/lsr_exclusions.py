"""Recheck a frozen LSR.W diagnostic as new exclusion sources appear."""
import random
from lsr_pairs import carry, controls, digest, require


def _pairs(xs):
    require(type(xs) is list and 0 < len(xs) <= 65536 and len(xs) % 2 == 0)
    for x in xs:
        carry(x)
    full = set(xs)
    require(len({x & 65535 for x in xs}) == len(xs))
    require(all((x ^ 1) in full for x in full))
    return {x & 65535 for x in xs}


def audit(xs, sources, *, expected, seed):
    """No mutation, no model answers. Preserve positions of all clean controls.

    Sources are already validated and projected by the caller. Every supplied
    word blocks its entire pair. Never infer completeness from a zero count.
    """
    require(type(seed) is int and type(sources) is dict and sources)
    words = _pairs(xs)
    require(digest(xs) == expected)
    blocked = set()
    counts = {}
    for name, items in sources.items():
        require(isinstance(name, str) and name and type(items) is list)
        for x in items:
            carry(x)
        keys = {x & 65535 for x in items}
        counts[name] = dict(rows=len(items), words=len(keys), hits=len(keys & words))
        blocked.update(keys)
    hits = words & blocked
    dirty = {x >> 1 for x in hits}
    replacements = {}
    if dirty:
        extra = controls(blocked | words, len(dirty), seed)
        even = [x for x in extra if not x % 2]
        random.Random(seed).shuffle(even)
        replacements = dict(zip(sorted(dirty), even))
    revised = [replacements[(x & 65535) >> 1] + carry(x)
               if (x & 65535) >> 1 in dirty else x for x in xs]
    clean = _pairs(revised)
    require(not (clean & blocked) and len(clean & words) == len(xs) - 2*len(dirty))
    return revised, dict(sources=counts, controls=len(xs), direct_hits=len(hits),
                         replaced_pairs=len(dirty), retained=len(xs)-2*len(dirty),
                         remaining=len(clean & blocked), before=expected, after=digest(revised),
                         admitted=False, training=False, model_evaluated=False)
