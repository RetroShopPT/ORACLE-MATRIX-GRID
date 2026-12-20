"""OLIE 5.0 pilot. Learn ADD/SUB CCR from labelled arithmetic examples."""
import json
import os
import platform
import random
import re
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
STATE = BASE / 'olie50.json'


def example(op, n, src, dst):
    modulus = 1 << n
    sign = modulus >> 1
    delta = 1 if op == 'ADD' else -1
    raw = dst + delta * src
    r = raw % modulus
    key = op + ''.join(str(int(x >= sign)) for x in (src, dst, r)) + str(int(r == 0))
    return key, r, raw


def label(op, n, src, dst):
    key, r, raw = example(op, n, src, dst)
    half = 1 << (n - 1)

    def signed(x):
        return (x + half) % (2 * half) - half

    s = signed(dst) + (1 if op == 'ADD' else -1) * signed(src)
    c = raw != r
    return key, ''.join(str(int(x)) for x in
                        (c, r >= half, r == 0, not -half <= s < half, c))


def check(op, n, a, b, r):
    # Independent bitwise carry/borrow and overflow identities.
    h = 1 << (n - 1)
    if op == 'ADD':
        carry = (a & b) | ((a | b) & ~r)
        overflow = (a ^ r) & (b ^ r)
    else:
        carry = (~b & a) | (~(b ^ a) & r)
        overflow = (a ^ b) & (b ^ r)
    c = bool(carry & h)
    return ''.join(str(int(x)) for x in (c, bool(r & h), not r, bool(overflow & h), c))


def train(seed):
    table = {}
    for op in ('ADD', 'SUB'):
        for a in range(16):
            for b in range(16):
                k, y = label(op, 4, a, b)
                if table.setdefault(k, y) != y:
                    raise ValueError('inconsistent labels')
    rng = random.Random(seed)
    count = 0
    for n in (8, 16, 32):
        h = 1 << (n - 1)
        edges = [0, 1, h-1, h, h+1, 2*h-1]
        for op in ('ADD', 'SUB'):
            if n == 8:
                pairs = ((a, b) for a in range(256) for b in range(256))
            else:
                pairs = [(a, b) for a in edges for b in edges]
                pairs.extend((rng.getrandbits(n), rng.getrandbits(n)) for _ in range(4096))
            for a, b in pairs:
                k, r, _ = example(op, n, a, b)
                if table.get(k) != check(op, n, a, b, r):
                    raise ValueError((op, n, a, b))
                count += 1
    return dict(table=table, verified=count, seed=seed, training=512)


def lookup(q):
    m = re.fullmatch(r'(?:NEO68K|M68K|68000) (ADD|SUB)\.([BWL]) SRC=(0X[0-9A-F]{1,8}|[0-9]{1,10}) DST=(0X[0-9A-F]{1,8}|[0-9]{1,10})\??', ' '.join(q.upper().split()))
    if not m or (BASE / 'OLIE50_OFF').exists():
        return None
    op, size, *args = m.groups()
    n = dict(B=8, W=16, L=32)[size]
    a, b = [int(x, 16 if x.startswith('0X') else 10) for x in args]
    if max(a, b) >= 1 << n:
        return None
    k, r, _ = example(op, n, a, b)
    try:
        flags = json.loads(STATE.read_text('utf8'))['table'][k]
    except (OSError, ValueError, TypeError, KeyError):
        return None
    if flags != check(op, n, a, b, r):
        return None
    answer = f'{op}.{size} dst=0x{r:0{n//4}X} | ' + ' '.join(
        f'{f}={v}' for f, v in zip('XNZVC', flags))
    return dict(answer=answer, node=platform.node(), route='olie50-ccr',
                status='verified_arithmetic', complete=True, generation_performed=False)


if __name__ == '__main__':
    root = BASE.parent.parent
    if not any(p.exists() for p in (BASE/'OLIE50_OFF', root/'olie-technical-v21/PAUSE',
                                    root/'olie-specialist-c68k-arm64-v1/PAUSE')):
        model = train(time.time_ns())
        tmp = STATE.with_suffix('.tmp')
        tmp.write_text(json.dumps(model), 'utf8')
        os.replace(tmp, STATE)
        print(len(model['table']), model['verified'], lookup('M68K ADD.B src=1 dst=127'))

