"""Measure label corruption missed by an unchanged projection manifest."""
import hashlib
import json
from statistics import median
from time import perf_counter_ns

from carry_sources import EXTERNAL, checked_snapshot

OPS = {
    "m68k": ("ADD.L D1,D0", "SUB.L D1,D0", "AND.L D1,D0", "OR.L D1,D0",
             "EOR.L D1,D0", "SWAP D0", "MOVE.B D1,D0", "MOVE.W D1,D0",
             "EXT.L D0", "NOT.L D0"),
    "arm64": ("add w0,w0,w1", "sub w0,w0,w1", "and w0,w0,w1", "orr w0,w0,w1",
              "eor w0,w0,w1", "ror w0,w0,#16", "bfi w0,w1,#0,#8",
              "bfi w0,w1,#0,#16", "sxth w0,w0", "mvn w0,w0"),
}


def encode(obj):
    return json.dumps(obj, separators=(",", ":")).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def make(domain):
    reg = "D" if domain == "m68k" else "W"
    rows, keys = [], []
    for i, op in enumerate(OPS[domain]):
        for bits in (8, 16, 32):
            x = (1 << bits) - 1 - i
            y = (0x12345678 + i) % (1 << bits)
            want = (x+y, x-y, x&y, x|y, x^y, x*65536+x//65536,
                    x//256*256+y%256, x//65536*65536+y%65536,
                    (x+32768)%65536-32768, ~x)[i] % (1 << 32)
            prompt = f"{reg}0={x}, {reg}1={y}. {op}. Unsigned {reg}0?"
            rows.append(dict(prompt=prompt, answer=str(want), operand_bits=bits))
            if i in (6, 7):
                mask = 255 if i == 6 else 65535
                tag = ("move.b-full", "move.w-full")[i-6] if reg == "D" else op
                key = (domain, tag, x & ~mask, y & mask)
            elif i == 8:
                key = (domain, "ext.l-full" if reg == "D" else op, x & 65535)
            else:
                key = (domain, op.lower(), x) if i in (5, 9) else (domain, op.lower(), x, y)
            keys.append(key)
    return encode(dict(domain=domain, source_scope="synthetic", seed=17,
                       practice_only=True, rows=rows)), keys


def fixture():
    raw = {}
    streams = {k: [] for k in EXTERNAL}
    for domain in OPS:
        raw[domain], keys = make(domain)
        streams["practice"].extend(keys)
    pins = {k: (len(v), digest(encode([k, v]))) for k, v in streams.items()}
    return raw, streams, pins, {k: digest(v) for k, v in raw.items()}


def baseline(raw, streams, pins, digests):
    return checked_snapshot(streams, pins)


def candidate(raw, streams, pins, digests):
    from practice_rows import checked_practice_snapshot
    return checked_practice_snapshot(raw, streams, pins, digests)


def score(fn):
    raw, streams, pins, digests = fixture()
    result = {}
    for domain in OPS:
        rejected = 0
        for i in range(30):
            pack = json.loads(raw[domain])
            row = pack["rows"][i]
            row["answer"] = str(int(row["answer"]) ^ 1)
            changed = dict(raw, **{domain: encode(pack)})
            try:
                # Model an incorrect label already present at file review.
                fn(changed, streams, pins, dict(digests, **{domain: digest(changed[domain])}))
            except ValueError as ex:
                if str(ex) != "incorrect destination":
                    raise
                rejected += 1
        result[domain] = rejected
    result["intact_rows"] = len(fn(raw, streams, pins, digests)["practice"])
    return result


def paired():
    args = fixture()
    times = [[], []]
    for i in range(102):
        for j in (i % 2, 1 - i % 2):
            start = perf_counter_ns()
            snapshot = (baseline, candidate)[j](*args)
            elapsed = (perf_counter_ns() - start) / 1e6
            if len(snapshot["practice"]) != 60:
                raise AssertionError("incorrect control")
            if i >= 2:
                times[j].append(elapsed)
    return [dict(p50_ms=median(t), p95_ms=sorted(t)[94], p99_ms=sorted(t)[98])
            for t in times]


if __name__ == "__main__":
    print(json.dumps(dict(baseline=score(baseline), candidate=score(candidate), cost=paired())))
