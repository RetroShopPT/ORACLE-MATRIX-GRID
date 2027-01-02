"""Read-only EXT.L exposure audit for trusted, caller-pinned synthetic inputs.

Only explicit executions can match a numerical task. Selection prompts expose
the input but ask for an instruction, so their counts remain separate.
"""
from collections import Counter
import re

from v45_semantic_audit import PREFIX, keys

OP = "EXT.L D0"
LIMIT = 100_000
PRACTICE = {
    "m68k": ("D", "EXT.L D0"),
    "arm64": ("W", "sxth w0,w0"),
}


def _project(record):
    if (type(record) is not dict or type(record.get("prompt")) is not str
            or len(record["prompt"]) > 512 or type(record.get("answer")) is not str
            or len(record["answer"]) > 10):
        raise ValueError("invalid row")
    family, (op, operands), _ = keys(record)
    if op != OP:
        raise ValueError("expected EXT.L only")
    if family == "execute":
        return family, operands[0]
    return family, int(PREFIX.fullmatch(record["prompt"])[2]) & 65535


def _practice_word(domain, record):
    if domain not in PRACTICE or type(record) is not dict or set(record) != {
            "prompt", "operand_bits", "answer"}:
        raise ValueError("invalid practice record")
    bits = record["operand_bits"]
    prompt = record["prompt"]
    if (type(bits) is not int or bits not in (8, 16, 32)
            or type(prompt) is not str or len(prompt) > 128):
        raise ValueError("invalid practice format")
    reg, op = PRACTICE[domain]
    match = re.fullmatch(
        rf"{reg}0=(0|[1-9][0-9]{{0,9}}), {reg}1=(0|[1-9][0-9]{{0,9}})\. "
        rf"{re.escape(op)}\. Unsigned {reg}0\?", prompt)
    if not match:
        raise ValueError("expected EXT.L or SXTH")
    x, y = map(int, match.groups())
    if max(x, y) >= 1 << bits:
        raise ValueError("practice operand overflow")
    word = x % 65536
    signed = int.from_bytes(word.to_bytes(2, "big"), "big", signed=True)
    if type(record["answer"]) is not str or record["answer"] != str(signed % 2**32):
        raise ValueError("practice label mismatch")
    return word


def exposure(train, target, *, practice=()):
    """Count row hits and distinct low words. Does not grant clearance.

    Supply EXT.L-only slices. Practice is a sequence of (domain, row) pairs.
    The caller verifies dataset identity and completeness before slicing.
    """
    if any(type(rows) not in (tuple, list) for rows in (train, target, practice)):
        raise ValueError("materialized inputs required")
    if not train or not target or len(train) + len(target) + len(practice) > LIMIT:
        raise ValueError("invalid scope size")
    numeric, menus, external = set(), set(), set()
    for row in train:
        family, word = _project(row)
        (numeric if family == "execute" else menus).add(word)
    for pair in practice:
        if type(pair) not in (list, tuple) or len(pair) != 2 or type(pair[0]) is not str:
            raise ValueError("invalid practice pair")
        external.add(_practice_word(*pair))

    selected = 0
    words = Counter()
    for row in target:
        family, word = _project(row)
        if family == "execute":
            words[word] += 1
        else:
            selected += 1

    def hits(source):
        shared = words.keys() & source
        return {"rows": sum(words[w] for w in shared), "distinct": len(shared)}

    return {
        "train_numeric_distinct": len(numeric),
        "train_menu_distinct": len(menus),
        "practice_distinct": len(external),
        "target_menus": selected,
        "target_numeric": words.total(),
        "target_distinct": len(words),
        "train_numeric_hits": hits(numeric),
        "train_menu_only_hits": hits(menus - numeric),
        "practice_hits": hits(external),
        "any_exposure": hits(numeric | menus | external),
        "numeric_comparable": bool(numeric and words),
        "clearance": False,
    }
