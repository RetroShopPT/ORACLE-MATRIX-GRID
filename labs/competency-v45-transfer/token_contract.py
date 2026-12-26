"""Experimental token-boundary validation for exact-answer evaluation."""
from paired_run import terminal


def decode_evidence(tokens, eos_ids, pad_id, budget, special_ids, decode):
    """Do not let a lossy tokenizer decode turn control tokens into a valid answer.

    EOS is consumed by terminal(); post-EOS padding remains permissible.
    A control/padding token in the payload is a malformed, incomplete answer,
    not a fatal batch error. Do not retain its text. Invalid generation
    structure remains a fatal batch error via terminal().
    """
    eos, specials = tuple(eos_ids), tuple(special_ids)
    if (type(pad_id) is not int or pad_id < 0
            or not eos or any(type(i) is not int or i < 0 for i in eos + specials)):
        raise ValueError("invalid token contract")
    payload, complete, count = terminal(tokens, eos, pad_id, budget)
    if not set(payload).isdisjoint(set(specials) | {pad_id}):
        return dict(text="", complete=False), count
    text = decode(payload)
    if not isinstance(text, str):
        raise ValueError("invalid decoded evidence")
    return dict(text=text, complete=complete), count
