"""Known aliases versus hard negatives. Every pair is synthetic and evaluation-only."""
from test_v42_exposure import native, ring
from v42_exposure import key


def pairs():
    for x in range(256):
        for n in range(1, 13):
            yield native(x, n), native(x + 256, n), True
            yield native(x, n), native(x ^ 128, n), False
    for read in range(8):
        for write in range(8):
            yield ring(read, write), ring(read+16, write+24), True
            yield ring(read, write), ring(read+1, write+1), False


def measure():
    cases = list(pairs())
    for name, fn in (("literal", lambda row: row["prompt"]), ("effective", key)):
        tp = fp = tn = fn_count = 0
        for a, b, expected in cases:
            match = fn(a) == fn(b)
            tp += match and expected
            fp += match and not expected
            tn += not match and not expected
            fn_count += not match and expected
        print(name, dict(pairs=len(cases), tp=tp, fp=fp, tn=tn, fn=fn_count))


if __name__ == "__main__":
    measure()
