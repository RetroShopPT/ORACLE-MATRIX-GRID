"""Opt-in aggregate diagnostics for the existing strict completion contract.

No model calls, raw evidence persistence, new scoring policy or retry logic.
The observation code describes token structure, not the cause of model output.
"""
from paired_run import terminal
from token_contract import decode_evidence

ARMS = ("baseline", "candidate")
FAMILIES = ("translate", "execute")
CODES = (
    "terminal_clean", "terminal_empty", "terminal_control_payload",
    "budget_clean", "budget_control_payload",
    "short_clean", "short_control_payload",
)
COMPLETE = frozenset(("terminal_clean", "terminal_empty"))


def inspect_completion(tokens, eos_ids, pad_id, budget, special_ids, decode):
    """Return original evidence/count plus a bounded structural diagnostic.

    Existing fatal validation stays fatal. Use exactly the existing decoding
    contract, including its treatment of padding/EOS; diagnostic data must
    never be used to rescue an incomplete answer. Materialize iterable
    contracts once, because the legacy decoder and this observer both use them.
    """
    eos, specials = tuple(eos_ids), tuple(special_ids)
    evidence, count = decode_evidence(tokens, eos, pad_id, budget, specials, decode)
    payload, ended, n = terminal(tokens, eos, pad_id, budget)
    if n != count:
        raise ValueError("diagnostic count differs from legacy contract")
    control = not set(payload).isdisjoint(set(specials) | {pad_id})
    if ended:
        code = ("terminal_control_payload" if control else
                "terminal_empty" if not payload else "terminal_clean")
    else:
        prefix = "budget" if len(tokens) == budget else "short"
        code = prefix + ("_control_payload" if control else "_clean")
    if evidence["complete"] != (code in COMPLETE):
        raise ValueError("diagnostic changed completion contract")
    return evidence, count, code


class Counts:
    """Only fixed enums and bounded counts, no ids, text, tokens or prompts.

    Caller must use the existing paired runner to validate row identities
    before accepting a final summary. This class checks completeness of
    counts, not pair identity; it cannot turn partial results into scores.
    """
    def __init__(self, expected):
        if (type(expected) is not dict or set(expected) != set(FAMILIES) or
                any(type(v) is not int or not 0 <= v <= 1000000 for v in expected.values())
                or not sum(expected.values())):
            raise ValueError("invalid expected family counts")
        self._expected = dict(expected)
        self._counts = {a: {f: {c: 0 for c in CODES} for f in FAMILIES} for a in ARMS}
        self._seen = {a: {f: 0 for f in FAMILIES} for a in ARMS}

    def add(self, arm, family, code):
        if arm not in ARMS or family not in FAMILIES or code not in CODES:
            raise ValueError("unknown diagnostic enum")
        if self._seen[arm][family] >= self._expected[family]:
            raise ValueError("too many diagnostic rows")
        self._counts[arm][family][code] += 1
        self._seen[arm][family] += 1

    def finish(self, paired_scores):
        """Require totals and incomplete counts to agree with strict scores.

        Return only fixed keys and integer counts. A successful summary is
        not an accuracy gain or authorization to change evaluation gates.
        """
        if type(paired_scores) is not dict:
            raise ValueError("missing paired scores")
        active = {f for f,n in self._expected.items() if n}
        if set(paired_scores) != active:
            raise ValueError("paired score families mismatch")
        for a in ARMS:
            for f in FAMILIES:
                n = self._expected[f]
                if self._seen[a][f] != n:
                    raise ValueError("partial diagnostic set")
                if not n:
                    continue
                score = paired_scores[f]
                incomplete = sum(v for c,v in self._counts[a][f].items() if c not in COMPLETE)
                if (type(score) is not dict or type(score.get("total")) is not int
                        or score["total"] != n
                        or type(score.get(a+"_incomplete")) is not int
                        or score[a+"_incomplete"] != incomplete):
                    raise ValueError("diagnostic/score count mismatch")
        return {a: {f: dict(self._counts[a][f]) for f in FAMILIES} for a in ARMS}
