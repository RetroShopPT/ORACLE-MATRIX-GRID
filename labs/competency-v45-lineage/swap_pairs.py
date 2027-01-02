"""Evaluation-only SWAP preflight. Never pass labels to the model."""
import re
from swap_exclusion import swap, orbit
from v45_semantic_audit import digest, execution

MODES = ("direct", "low", "high")
SYSTEM = "Solve the trace. Output only an unsigned decimal integer."


def build(xs):
    if not xs or len({orbit(x) for x in xs}) != len(xs) or any(x == swap(x) for x in xs):
        raise ValueError("invalid input set")
    result = []
    for x in xs:
        upper, lower = divmod(x, 65536)
        y = execution("SWAP D0", x, 0)[1]
        if y != lower * 65536 + upper:
            raise ValueError("inconsistent references")
        prompt = f"NEO68000 SWAP D0 (D0=w0, D1=w1). Ignore flags. w0={x}, w1=0. "
        for mode, query, label in (
            ("direct", "After ror w0,w0,#16 unsigned w0?", y),
            ("low", "Before rotation, unsigned low 16 bits of w0?", lower),
            ("high", "Before rotation, unsigned high 16 bits of w0?", upper),
        ):
            result.append(dict(mode=mode, prompt=prompt+query, answer=str(label)))
    return result


def verify(xs, expected_digest, rows, measure, *, limit, context):
    """measure(prompt, answer) returns templated length and answer length without EOS."""
    if digest(xs) != expected_digest or rows != build(xs):
        raise ValueError("input, prompt order or label changed")
    if any(type(n) is not int or n <= 0 for n in (limit, context)):
        raise ValueError("invalid budget")
    maxima = {m:0 for m in MODES}
    longest = 0
    for row in rows:
        plen, alen = measure(row["prompt"], row["answer"])
        if any(type(n) is not int or n <= 0 for n in (plen, alen)):
            raise ValueError("invalid token counts")
        if alen + 1 > limit or plen + limit > context:
            raise ValueError("generation or context limit")
        maxima[row["mode"]] = max(maxima[row["mode"]], alen+1)
        longest = max(longest, plen)
    return dict(pairs=len(xs), rows_sha256=digest(rows), max_answer_with_stop=maxima,
                max_prompt=longest, limit=limit, context=context)


def diagnose(x, direct, low, high):
    """Only for independently verified, complete generations in the stated order."""
    def parse(s, bits):
        if type(s) is str and re.fullmatch(r"0|[1-9][0-9]{0,9}", s) and int(s)<1<<bits:
            return int(s)
        return None
    target = swap(x)
    d, lo, hi = parse(direct, 32), parse(low, 16), parse(high, 16)
    mismatch = "low" if lo != x & 65535 else "high" if hi != x >> 16 else None
    assisted = None if lo is None or hi is None else lo * 65536 + hi
    return dict(direct_correct=d == target, assisted_correct=assisted == target,
                first_component_error=mismatch, direct_invalid=d is None,
                assisted_invalid=assisted is None)
