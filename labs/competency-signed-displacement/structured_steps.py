"""Experimental four-field supervision for signed-displacement arithmetic.

No inference, training, dataset admission or routing side effects.
Exact full trace and final-answer accuracy are deliberately separate.
"""
import re
from signed_displacement import steps, prompt, key

FIELDS = ("low_byte", "signed_displacement", "unwrapped", "result")
SYSTEM = (
    "Solve the arithmetic exercise. Respond with exactly four comma-separated "
    "decimal integers, in this order: low byte, signed displacement, unwrapped "
    "sum, wrapped result. No labels or explanation."
)
INTEGER = re.compile(r"-?(?:0|[1-9][0-9]{0,10})", re.ASCII)


def encode(pc, encoded):
    return ",".join(str(steps(pc, encoded)[field]) for field in FIELDS)


def score(pc, encoded, response):
    expected = steps(pc, encoded)
    parts = response.strip(" \t\r\n").split(",") if isinstance(response, str) and len(response) <= 128 else []
    values = {}
    if len(parts) == len(FIELDS):
        for field, part in zip(FIELDS, parts):
            part = part.strip(" \t")
            if INTEGER.fullmatch(part):
                values[field] = int(part)
    correct = {field: field in values and values[field] == expected[field] for field in FIELDS}
    first = next((field for field in FIELDS if not correct[field]), None)
    format_ok = len(values) == len(FIELDS)
    return {
        "format_ok": format_ok,
        "field_correct": correct,
        "final_correct": correct["result"] if format_ok else False,
        "trace_correct": format_ok and all(correct.values()),
        "first_wrong_field": first if format_ok else None,
    }


def example(pc, encoded):
    return {
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": prompt(pc, encoded)},
            {"role": "assistant", "content": encode(pc, encoded)},
        ],
        "operand_key": list(key(prompt(pc, encoded))),
    }
