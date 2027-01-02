"""Synthetic scoring only. No prompts, transport or model calls."""
import re
from collections import Counter

from ext_steps import grade


def loose(x, word, mode, text):
    # Constructed baseline: extract decimal integers anywhere, then grade.
    values = tuple(map(int, re.findall(r"-?\d+", text)))
    if len(values) != (1 if mode == "direct" else 4):
        return False, "format"
    return grade(x, word, values)


def cases(x, word):
    b = x % 256
    signed = int.from_bytes(bytes([b]), "big", signed=True)
    fields = [b, int(signed < 0), signed, word]
    for mode, values in (("direct", [word]), ("steps", fields)):
        valid = " ".join(map(str, values))
        yield mode, valid, "clean"
        for bad in ("+" + valid, "0" + valid, valid + ".", valid + "\n",
                    "maybe " + valid, valid + "?", "[" + valid + "]",
                    valid.translate(str.maketrans("0123456789", "０１２３４５６７８９"))):
            yield mode, bad, "invalid"
        for i in range(len(values)):
            altered = values.copy()
            altered[i] ^= 1
            yield mode, " ".join(map(str, altered)), "mutated"


def measure(inputs, scorer):
    result = Counter()
    for x, word in inputs:
        for mode, reply, label in cases(x, word):
            exact, first = scorer(x, word, mode, reply)
            result[label] += 1
            result[label + "_exact"] += exact
            result[label + "_format"] += first == "format"
            if label == "mutated" and exact and first in ("byte", "sign", "signed"):
                result["masked"] += 1
    return dict(result)


def universe():
    for b in range(256):
        signed = int.from_bytes(bytes([b]), "big", signed=True)
        yield b, int.from_bytes(signed.to_bytes(2, "big", signed=True), "big")


if __name__ == "__main__":
    from ext_text import score
    for implementation in (loose, score):
        print(implementation.__name__, measure(universe(), implementation))
