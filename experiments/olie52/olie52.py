"""OLIE 5.2: local checked C examples, no execution of user code."""
import hashlib
import platform
import re
from pathlib import Path

BASE = Path(__file__).resolve().parent
STAMP = BASE / 'verified52.txt'


def source(op, bits):
    t = f'uint{bits}_t'
    expr = f'({t})(a + b) < a' if op == 'carry' else 'a < b'
    return f'#include <stdint.h>\nint {op}{bits}({t} a, {t} b) {{\n    return {expr};\n}}\n'


def digest():
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def lookup52(q):
    m = re.fullmatch(r'(?:escreve|cria|gera) uma (?:função|funcao) em c para calcular o (carry de uma soma|borrow de uma (?:subtração|subtracao)) de dois uint(16|32)_t[.?]?', ' '.join(q.lower().split()))
    if not m or (BASE/'OLIE52_OFF').exists():
        return None
    try:
        if STAMP.read_bytes() != digest().encode():
            return None
    except OSError:
        return None
    op = m[1].split()[0]
    note = 'transporte na soma' if op == 'carry' else 'empréstimo na subtração a - b'
    answer = '~~~c\n' + source(op, m[2]) + '~~~\nDevolve 1 se houver ' + note + ' sem sinal e 0 caso contrário.'
    return dict(answer=answer, status='tested_example', route='olie52-c', complete=True,
                generation_performed=False, node=platform.node())

