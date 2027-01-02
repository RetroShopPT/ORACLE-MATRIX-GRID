"""Read-only numerical v42 holdout construction and paired scoring."""
from collections import Counter
import random
import re
from v42_exposure import PATTERNS, key, require, digest, batch

FAMILIES = tuple(f for f in PATTERNS if f != "arm64_native")


def canonical(row):
    """Treat shared numerical operations as the same across domain prefixes."""
    family = row["family"]
    if family not in FAMILIES:
        return None
    d = row["domain"]
    prefix = d.upper() + ": "
    require(row["prompt"].startswith(prefix), "domain prefix")
    return key(dict(row, domain="arm64", prompt="ARM64: " + row["prompt"][len(prefix):]))


def select(problem, bank_rows, practice, seed, per_family=2):
    """Return original synthetic cases, excluding all known shared v42 bank keys.

    problem(f,x,b,n) must return the original v42 prompt and answer.
    Other curricula and model pretraining are not claimed covered.
    """
    require(type(per_family) is int and 1 <= per_family <= 8, "size")
    seen = set()
    for r in bank_rows:
        k = canonical(r)
        if k is not None:
            seen.add(k)
    practice_prompts = {r["prompt"] for r in practice}
    practice_unprefixed = {re.sub(r"^[A-Z0-9]+: ", "", p) for p in practice_prompts}
    rng = random.Random(seed)
    result = []
    sizes = Counter()
    previous = {}
    for _ in range(per_family):
        for f, family in enumerate(FAMILIES):
            for attempt in range(5000):
                # New register values; preserve operand width and shift bounds.
                x, b, n = rng.randrange(250000, 900000), rng.randrange(65536), rng.randrange(1,13)
                q, a = problem(f,x,b,n)
                row = dict(family=family, domain="m68k", prompt="M68K: " + q, answer=str(a))
                k = canonical(row)
                # Ensure that a constant prediction cannot pass both cases of a family.
                if family in previous:
                    prior = previous[family]
                    if str(a) == prior["answer"]:
                        continue
                    if family == "branch" and (b%256>=128) == (prior["operands"][2]%256>=128):
                        continue
                if k not in seen and q not in practice_unprefixed:
                    seen.add(k)
                    result.append(dict(row, operands=[f,x,b,n]))
                    sizes[family] += 1
                    previous[family] = result[-1]
                    break
            else:
                raise ValueError("insufficient disjoint cases: "+family)
    return result, dict(sizes)


def parse(text):
    if type(text) is str and re.fullmatch(r"[0-9]{1,10}",text.strip(),re.ASCII):
        value=int(text)
        if 0 <= value < 2**32:
            return value
    return None


def score(panel, results):
    """Paired strict scores. No dropping invalid outputs or changing panel."""
    require(len(panel)>0 and len({canonical(r) for r in panel})==len(panel), "panel duplication")
    total=Counter(dict.fromkeys(("n","base","candidate","wins","losses","base_invalid","candidate_invalid"),0))
    per={}
    for i,(r,answer) in enumerate(zip(panel,results,strict=True)):
        index,baseline,candidate=answer
        require(index==i,"order")
        for value in (baseline,candidate):
            require(value is None or (type(value) is int and 0<=value<2**32),"invalid typed prediction")
        truth=int(r["answer"])
        a,b=baseline==truth,candidate==truth
        g=per.setdefault(r["family"],Counter(dict.fromkeys(total,0)))
        v=dict(n=1,base=int(a),candidate=int(b),wins=int(b and not a),losses=int(a and not b),
               base_invalid=int(baseline is None),candidate_invalid=int(candidate is None))
        total.update(v);g.update(v)
    return dict(total=dict(total),families={f:dict(v) for f,v in per.items()})
