"""Experimental, exact unsigned low-word addition carry-out; no model calls.

This is an arithmetic exercise, not the complete CCR/X semantics of an
MC68000 instruction. No production routing or curriculum installation.
"""
import re

FIELDS = ("low_x", "low_y", "wide_sum", "carry_out")
SYSTEM = (
    "Solve the arithmetic exercise. Respond with exactly four comma-separated "
    "unsigned decimal integers: low_x, low_y, wide_sum including carry-in, "
    "carry_out. No explanations."
)
WORD = r"(0|[1-9][0-9]{0,9})"
PATTERN = re.compile(
    r"(?:M68K: )?Add low 16 bits of " + WORD + r" and " + WORD +
    r" with carry-in ([01])\. Return carry-out\.", re.ASCII)
UINT = re.compile(r"0|[1-9][0-9]{0,5}", re.ASCII)


def steps(x, y, cin):
    if (type(x) is not int or type(y) is not int or type(cin) is not int
            or not 0 <= x < 2**32 or not 0 <= y < 2**32 or cin not in (0, 1)):
        raise ValueError("uint32 operands and one-bit carry-in required")
    a, b = x & 0xffff, y & 0xffff
    wide = a + b + cin
    return (a, b, wide, (wide >> 16) & 1)


def parse(question):
    if type(question) is not str or len(question) > 100:
        return None
    match = PATTERN.fullmatch(question)
    if not match:
        return None
    x, y, cin = map(int, match.groups())
    if x >= 2**32 or y >= 2**32:
        return None
    return x, y, cin


def prompt(x, y, cin):
    steps(x, y, cin)
    return f"M68K: Add low 16 bits of {x} and {y} with carry-in {cin}. Return carry-out."


def operand_key(x, y, cin):
    # Addition is commutative: exclude swapped operands and discarded high bits.
    a, b, _, _ = steps(x, y, cin)
    return (min(a, b), max(a, b), cin)


def exclusion_key(question):
    # Other current V42 curriculum domains use the identical arithmetic grammar.
    # This additional normalization is only for exclusion, never service routing.
    if type(question) is not str:
        return None
    q = re.sub(r"^(?:MC68000|ARM64|C|CPP|VERILOG|PYTHON|SWIFT|LOGIC): ", "", question, count=1)
    args = parse(q)
    return operand_key(*args) if args is not None else None


def lookup(question):
    args = parse(question)
    if args is None:
        return None
    return {"answer": str(steps(*args)[-1]), "complete": True,
            "generation_performed": False}


def wrap_lookup(original):
    """The original batch owns admission, exceptions and fallback. Opt-in only."""
    def resolve(question):
        exact = lookup(question)
        return exact if exact is not None else original(question)
    return resolve


def encode(x, y, cin):
    return ",".join(map(str, steps(x, y, cin)))


def score(x, y, cin, response):
    expected = steps(x, y, cin)
    parts = response.strip(" \t\r\n").split(",") if type(response) is str and len(response) <= 64 else []
    values = {}
    if len(parts) == len(FIELDS):
        for i, part in enumerate(parts):
            token = part.strip(" \t")
            if UINT.fullmatch(token):
                values[i] = int(token)
    field_correct = {name: values.get(i) == expected[i] for i, name in enumerate(FIELDS)}
    format_ok = len(values) == len(FIELDS)
    return {"format_ok": format_ok, "field_correct": field_correct,
            "final_correct": format_ok and field_correct["carry_out"],
            "trace_correct": format_ok and all(field_correct.values()),
            "first_wrong_field": next((k for k in FIELDS if not field_correct[k]), None) if format_ok else None}


def example(x, y, cin):
    return {"messages": [{"role": "system", "content": SYSTEM},
                         {"role": "user", "content": prompt(x, y, cin)},
                         {"role": "assistant", "content": encode(x, y, cin)}],
            "operand_key": list(operand_key(x, y, cin))}
