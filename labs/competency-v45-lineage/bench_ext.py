"""Fixed EXT.L fault injection, evaluation only. Never reads model output."""
import hashlib
import json
import subprocess
import sys
import time
from collections import Counter

from test_v45_semantic_audit import row
from v45_semantic_audit import execution, keys

OP = "EXT.L D0"


def reference(binary):
    output = subprocess.check_output([binary], timeout=10)
    values = tuple(map(int, output.splitlines()))
    if len(values) != 65536:
        raise ValueError("incomplete C reference")
    for word, value in enumerate(values):
        if execution(OP, 0xA55A0000 + word, 17) != ((word,), value):
            raise ValueError("C and V45 disagree")
    return values


def fixtures(values):
    # Both signs, boundary values and a one-to-one mapping of low words.
    for i in range(256):
        word = i * 257 if i not in (127, 128) else (32767 if i == 127 else 32768)
        value = values[word]
        x = ((0x5A5A ^ i) << 16) + word
        item = row(OP, x, 0xABCD0000 + i, answer=value)
        sign, high = value >> 31, value >> 16
        good = (word, sign, high, value)
        # One clean observation, four distinct first faults and one masked fault.
        yield item, good, "ok"
        yield item, (word ^ 1, sign, high, value ^ 1), "word"
        yield item, (word, 1-sign, high ^ 65535, value ^ 0xFFFF0000), "sign"
        yield item, (word, sign, high ^ 65535, value ^ 0xFFFF0000), "fill"
        yield item, (word, sign, high, value ^ 1), "write"
        yield item, (word, 1-sign, high, value), "sign"


def direct(item, steps):
    try:
        keys(dict(item, answer=str(steps[-1])))
    except ValueError:
        return False, "unknown"
    return True, "ok"


def score(check, cases):
    result = Counter()
    for item, steps, label in cases:
        match, stage = check(item, steps)
        result["final_correct"] += match
        result["stage_correct"] += stage == label
        result["faults_located"] += stage == label != "ok"
        result["masked_found"] += match and stage == label != "ok"
        result["false_alerts"] += label == "ok" and stage != "ok"
    return dict(result)


def run(binary, paired=True):
    values = reference(binary)
    cases = list(fixtures(values))
    if len({keys(item)[2] for item, _, _ in cases}) != 256:
        raise ValueError("non-unique effective operands")
    print(json.dumps({"sha256": hashlib.sha256(json.dumps(cases, sort_keys=True,
          separators=(",", ":")).encode()).hexdigest(), "c_agreement": len(values),
          "unique_operands": 256, "observations": len(cases)}))
    paths = [direct]
    if paired:
        from ext_trace import diagnose
        paths.append(diagnose)
    for check in paths:
        print(json.dumps({check.__name__: score(check, cases)}))
    elapsed = {fn.__name__: [] for fn in paths}
    for i in range(31):
        for fn in paths[::1 if i % 2 == 0 else -1]:
            start = time.perf_counter_ns()
            for item, steps, _ in cases:
                fn(item, steps)
            elapsed[fn.__name__].append(time.perf_counter_ns() - start)
    print(json.dumps({"batch_ms_p50_p95": {
        name: [round(sorted(times)[k] / 1e6, 3) for k in (15, 29)]
        for name, times in elapsed.items()}}))


if __name__ == "__main__":
    run(sys.argv[1], sys.argv[2:] != ["--baseline"])
