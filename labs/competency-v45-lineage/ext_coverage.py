"""Aggregate coverage of EXT.L low words across two evaluation splits.

Trusted callers pin and slice all sources first. No bank creation, selection,
change of split, model inference, or clearance. Inputs stay in memory.
"""
from v45_semantic_audit import PREFIX
from ext_exposure import LIMIT, _practice_word, _project

SIGN = 1 << 15
EDGES = frozenset((0, SIGN - 1, SIGN, 2 * SIGN - 1))


def _words(rows, contexts=None):
    numbers, menus = set(), set()
    for row in rows:
        kind, word = _project(row)
        (numbers if kind == "execute" else menus).add(word)
        if contexts is not None and kind == "execute":
            match = PREFIX.fullmatch(row["prompt"])
            # PREFIX and keys enforce a single canonical task template.
            context = (row["prompt"].split(" ", 1)[0], int(match[2]) >> 16, int(match[3]))
            contexts.setdefault(word, set()).add(context)
    return numbers, menus


def _controls(words, contexts):
    """Count each suffix once, even when several contexts match."""
    matched = 0
    unmatched = 0
    for word in words:
        if word >= SIGN or word + SIGN not in words:
            continue
        if contexts[word].isdisjoint(contexts[word + SIGN]):
            unmatched += 1
        else:
            matched += 1
    return dict(controlled=matched, different_context=unmatched)


def _profile(words):
    clear = {w for w in words if w < SIGN}
    negative = len(words) - len(clear)
    zero = int(0 in clear)
    return dict(distinct=len(words), positive=len(clear) - zero, zero=zero,
                negative=negative, edges=len(EDGES & words),
                balanced_capacity=2 * min(len(clear), negative),
                sign_pairs=sum((w | SIGN) in words for w in clear))


def coverage(train, validation, test, *, practice, reserved, diagnostic_words,
             controlled=False):
    """Count surviving executions, excluding ambiguous overlap on both sides.

    Both menus and executions from the reserved slice are prior exposure.
    diagnostic_words is a sequence of already projected 16-bit integers.
    Empty optional sources must be explicit. Unseen inputs are an upper bound.
    With controlled=True, require the same CPU, high half of D0 and D1
    for at least one pair of executions per surviving 15-bit suffix.
    """
    if type(controlled) is not bool:
        raise ValueError("invalid controlled mode")
    sources = (train, validation, test, practice, reserved, diagnostic_words)
    if any(type(rows) not in (tuple, list) for rows in sources):
        raise ValueError("materialized sources required")
    if not train or not validation or not test or sum(map(len, sources)) > LIMIT:
        raise ValueError("invalid scope size")
    if any(type(w) is not int or not 0 <= w < 65536 for w in diagnostic_words):
        raise ValueError("invalid diagnostic word")
    practice_words = set()
    for pair in practice:
        if type(pair) not in (tuple, list) or len(pair) != 2 or type(pair[0]) is not str:
            raise ValueError("invalid practice pair")
        practice_words.add(_practice_word(*pair))

    numeric, menus = _words(train)
    contexts = ({}, {}) if controlled else (None, None)
    val, val_menu = _words(validation, contexts[0])
    tst, tst_menu = _words(test, contexts[1])
    prior, prior_menu = _words(reserved)
    shared = val & tst
    # Count each removal only once, attributed to the first matching source.
    exclusions = (
        ("training", numeric | menus),
        ("practice", practice_words),
        ("evaluation_menus", val_menu | tst_menu),
        ("shared_execution", shared),
        ("reserved", prior | prior_menu),
        ("diagnostics", set(diagnostic_words)),
    )

    def evaluate(words, context):
        left = words.copy()
        removed = {}
        for label, forbidden in exclusions:
            before = len(left)
            left.difference_update(forbidden)
            removed[label] = before - len(left)
        result = dict(initial=len(words), removed=removed, remaining=_profile(left))
        if controlled:
            result["sign_pair_context"] = _controls(left, context)
        return result

    seen = val | tst
    for _, forbidden in exclusions:
        seen.update(forbidden)
    # A sign pair has a unique 15-bit suffix. Either exposed member blocks it.
    blocked_pairs = {w % SIGN for w in seen}
    return dict(validation=evaluate(val, contexts[0]), test=evaluate(tst, contexts[1]),
                unseen_upper_bound=dict(words=65536 - len(seen),
                                        sign_pairs=SIGN - len(blocked_pairs),
                                        edges=len(EDGES - seen)),
                clearance=False)
