"""Model-independent holdout selection for a known, verified M68K v44 lineage."""
import random

from commutative_carry_overlap import FAMILY, canonical


def choose_holdout(question, operand_key, lineage_rows, practice_rows,
                   earlier_rows, bank_exact, prior_regression, prior_cases,
                   seed, extra_keys=()):
    """Exclude exact prompts and recognized operand projections.
    ADD.B carry-only pairs are unordered throughout selection.
    Only the explicitly attested prior regression is reusable as regression.
    Unknown practice and prior evaluation projections are counted. Bank
    prompts without a recognized carry key have exact-text protection only.
    """
    if len(prior_regression) != len(prior_cases) or len(prior_regression) != 20:
        raise ValueError("unexpected previous regression size")

    def project(row):
        return canonical(operand_key(row))

    lineage_keys = {project(r) for r in lineage_rows}
    if None in lineage_keys:
        raise ValueError("unrecognized lineage operand")
    practice_keys = {k for r in practice_rows if (k := project(r)) is not None}
    earlier_keys = {k for r in earlier_rows if (k := project(r)) is not None}
    root_keys = {project(r) for r in prior_regression}
    if None in root_keys or len(root_keys) != 20:
        raise ValueError("invalid root regression keys")
    extra_keys = {canonical(k) for k in extra_keys}
    # Bank membership is a novelty exclusion, not evidence of training.
    # The reviewed projector accepts prompt-only rows (as for earlier evals).
    bank_exact = set(bank_exact)
    bank_carry = set()
    for prompt in bank_exact:
        key = project({"prompt": prompt})
        if key is not None and key[:2] == FAMILY:
            bank_carry.add(key)
    excluded = lineage_keys | practice_keys | earlier_keys | root_keys | extra_keys | bank_carry
    exact = {r["prompt"] for r in lineage_rows + practice_rows + earlier_rows + prior_regression}
    exact |= bank_exact
    # Regression is previously evaluated, deliberately not counted as novel.
    regression, reg_cases = [], []
    actual = lineage_keys | practice_keys
    actual_exact = {r["prompt"] for r in lineage_rows + practice_rows}
    for r, case in zip(prior_regression, prior_cases):
        if project(r) not in actual and r["prompt"] not in actual_exact:
            regression.append(r)
            reg_cases.append(case)
    if len(regression) < 10:
        raise ValueError("insufficient uncontaminated prior regression cases")
    rng = random.Random(seed)
    novel, novel_cases = [], []
    seen = set(excluded)
    for op in range(10):
        count = 0
        for _ in range(4000):
            x, y = rng.getrandbits(32), rng.getrandbits(32)
            item = question(op, x, y)
            key = project(item)
            if key is None:
                raise ValueError("unrecognized fresh operand")
            if key in seen or item["prompt"] in exact:
                continue
            seen.add(key)
            novel.append(item)
            novel_cases.append((op, x, y))
            count += 1
            if count == 2:
                break
        if count != 2:
            raise ValueError("insufficient disjoint competence cases")
    combined = novel + regression
    if len({project(r) for r in combined}) != len(combined):
        raise ValueError("evaluation collision")
    if ({project(r) for r in novel} & excluded
            or {r["prompt"] for r in novel} & exact):
        raise ValueError("fresh exclusion collision")
    return dict(novel=novel, novel_cases=novel_cases,
                regression=regression, regression_cases=reg_cases,
                lineage_rows=len(lineage_rows), lineage_unique_keys=len(lineage_keys),
                practice_rows=len(practice_rows),
                practice_recognized=sum(project(r) is not None for r in practice_rows),
                earlier_rows=len(earlier_rows),
                earlier_recognized=sum(project(r) is not None for r in earlier_rows),
                extra_keys=len(extra_keys), bank_carry_keys=len(bank_carry),
                novel_projected_hits=0, novel_exact_hits=0,
                old_regression_excluded=20-len(regression))
