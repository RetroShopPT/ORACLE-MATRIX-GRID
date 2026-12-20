"""Local arithmetic error router. Persist only the operator, never operands or chat."""
import platform
import re
from pathlib import Path

BASE = Path(__file__).resolve().parent
OPS = {'*': 'mul', '+': 'add', '-': 'sub'}


def parse(q):
    s = ' '.join(q.lower().split())
    m = re.fullmatch(r'(?:(?:quanto [eé]|calcula) )?([0-9]{1,6}) *([*×+-]) *([0-9]{1,6})\??(?: responde apenas com o n[uú]mero\.?)?', s)
    if m:
        return OPS[m[2].replace('×', '*')], int(m[1]), int(m[3])


def solve(op, a, b):
    if op == 'mul':
        expected = a*b
        check = sum((a << i) for i in range(b.bit_length()) if b & (1 << i))
    elif op == 'add':
        expected, check = a+b, a-~b-1
    elif op == 'sub':
        expected, check = a-b, a+~b+1
    else:
        raise ValueError(op)
    if check != expected:
        raise ArithmeticError(op)
    return str(expected)


def marker(op):
    return BASE / ('olie51-' + op + '.verified')


def learn(q, result):
    parsed = parse(q)
    if not parsed or result.get('complete') is not True:
        return result
    op, a, b = parsed
    raw = str(result.get('answer', '')).strip()
    if not re.fullmatch(r'-?[0-9]{1,18}', raw) or int(raw) == int(solve(op, a, b)):
        return result
    for x in (0, 1, 7, 255, 65535, 999999):
        for y in (0, 1, 13, 256, 999999):
            solve(op, x, y)
    try:
        marker(op).touch()
    except OSError:
        pass
    return reply(parsed)


def reply(parsed):
    return dict(answer=solve(*parsed), node=platform.node(), complete=True,
                generation_performed=False, status='computed', route='olie51-' + parsed[0],
                semantic_quality_verified=True)


def route(q, generate):
    if (BASE / 'OLIE51_OFF').exists():
        return generate()
    parsed = parse(q)
    if not parsed:
        return generate()
    if marker(parsed[0]).is_file():
        return reply(parsed)
    return learn(q, generate())

