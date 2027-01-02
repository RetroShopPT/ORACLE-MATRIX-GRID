"""SWAP scoring for ordered, unmodified generation suffixes only."""
from swap_pairs import build, diagnose


def score_triplet(x, outputs, *, eos, pad, specials, decode, evidence, budget=16):
    """Use generation EOS, and decode_evidence from the pinned V45 transfer lab.

    Each item is (originating prompt, raw token suffix). Never append padding
    manually: it may be indistinguishable from a genuine end of sequence.
    """
    rows = build([x])
    if len(outputs) != 3:
        raise ValueError("partial triplet")
    eos, specials = tuple(eos), tuple(specials)
    answers, incomplete = [], []
    for row, (prompt, tokens) in zip(rows, outputs):
        if prompt != row["prompt"]:
            raise ValueError("generation does not match prompt order")
        item, _ = evidence(tuple(tokens), eos, pad, budget, specials, decode)
        if type(item.get("complete")) is not bool or type(item.get("text")) is not str:
            raise ValueError("invalid evidence")
        if not item["complete"]:
            incomplete.append(row["mode"])
        answers.append(item["text"] if item["complete"] else None)
    return dict(diagnose(x, *answers), incomplete=incomplete)
