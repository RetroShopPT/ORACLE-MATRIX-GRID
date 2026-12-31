"""Generate and score a frozen, evaluation-only ring buffer challenge offline."""
import hashlib
import json
import re
from collections import Counter

CAPACITIES = tuple(1 << i for i in range(5, 13))
FIELDS = ("read", "write", "used", "free")
RING = re.compile(r"[A-Z0-9]+: Ring capacity (\d+), one empty slot\. Read index=(\d+) modulo capacity, write index=(\d+) modulo capacity\. Free slots\?", re.ASCII)


def check(ok, message):
    if not ok:
        raise ValueError(message)


def fingerprint(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def trace(n, x, y):
    check(all(type(z) is int and 0 <= z < 2**32 for z in (n, x, y)), "invalid operands")
    check(2 <= n <= 4096 and not n & (n-1), "unsupported capacity")
    read, write = x % n, y % n
    used = write-read if write >= read else n-read+write
    return read, write, used, n-1-used


def index_banks(paths, pins):
    """Project every domain and split, including other evaluations, to one key space."""
    check(len(paths) == len(pins) == 2 and len(set(pins)) == 2, "need two bank pins")
    excluded = set()
    for g, (path, pin) in enumerate(zip(paths, pins), 1):
        check(path.is_file() and not path.is_symlink() and path.stat().st_size <= 24_000_000, "file")
        raw = path.read_bytes()
        check(hashlib.sha256(raw).hexdigest() == pin, "bank fingerprint")
        lines = raw.splitlines()
        check(len(lines) == 60000, "truncated bank")
        counts = Counter()
        for i, line in enumerate(lines):
            if b"ring" not in line.lower():
                continue
            r = json.loads(line)
            if r["family"] != "ring":
                check("ring capacity" not in r["prompt"].lower(), "unexpected family")
                continue
            m = RING.fullmatch(r["prompt"])
            check(m and r["id"] == f"v42-{g}-{i}" and r["prompt"].startswith(r["domain"].upper()+": "), "invalid ring")
            n, x, y = map(int, m.groups())
            read, write, used, free = trace(n, x, y)
            check(str(free) == r["answer"], "inconsistent label")
            excluded.add((n, read, write))
            counts[r["split"]] += 1
        check(counts == {"train": 4800, "validation": 600, "test": 600}, "incomplete partitions")
    return excluded


def candidates():
    for n in CAPACITIES:
        for i, used in enumerate((0, 1, 2, n//2-1, n//2, n//2+1, n-2, n-1)):
            for offset in range(n):
                read = (offset + 7*i + n//2) % n
                write = (read + used) % n
                yield n, i, read, write


def verify_pool():
    """Compact reference for checking the complete pool against an independent C walk."""
    h = hashlib.sha256()
    for n, i, x, y in candidates():
        values = (n, i, *trace(n, x, y))
        h.update((" ".join(map(str, values))+"\n").encode())
    return h.hexdigest()


def select(excluded):
    chosen = {}
    for n, i, read, write in candidates():
        if (n, i) in chosen or (n, read, write) in excluded:
            continue
        # Raw indices outside the two bank ranges. Distinct text alone is insufficient.
        x, y = 1048576+read, 524288+write
        chosen[n, i] = {"id": fingerprint([n, x, y]), "n": n, "x": x, "y": y}
    check(len(chosen) == 64, "stratum exhausted")
    return list(chosen.values())


def freeze(paths, pins, c_digest):
    check(verify_pool() == c_digest, "C reference mismatch")
    excluded = index_banks(paths, pins)
    before, after = select(set()), select(excluded)

    def collisions(rows):
        # Independent check with masks rather than the selector's modulo arithmetic.
        return sum((c["n"], c["x"] & (c["n"]-1), c["y"] & (c["n"]-1)) in excluded for c in rows)

    check(not collisions(after), "exposure")
    return dict(schema=1, purpose="evaluation_only", bank_pins=list(pins), reference=c_digest,
                excluded_keys=len(excluded), before=collisions(before), after=collisions(after),
                cases=after, training=False, model_evaluated=False)


def requests_for(manifest, pin, mode):
    check(fingerprint(manifest) == pin and manifest["purpose"] == "evaluation_only", "manifest pin")
    check(mode in ("direct", "steps"), "mode")
    for case in manifest["cases"]:
        n, x, y = (case[k] for k in ("n", "x", "y"))
        prompt = (f"ARM64: Ring capacity {n}, one empty slot. Read index={x} modulo capacity, "
                  f"write index={y} modulo capacity. Free slots?")
        if mode == "steps":
            prompt += " Return reduced read, reduced write, used and free as four space-separated integers."
        else:
            prompt += " Return one integer."
        yield case["id"], prompt


def score(manifest, pin, mode, responses):
    """Keep IDs, per-item verdicts and counts only. Never persist free-form output."""
    expected = dict(requests_for(manifest, pin, mode))
    answers = {}
    for uid, reply in responses:
        check(uid in expected and uid not in answers, "unknown or repeated id")
        answers[uid] = reply
    fields = FIELDS if mode == "steps" else ("free",)
    items = []
    for c in manifest["cases"]:
        uid = c["id"]
        reply = answers.get(uid)
        verdict = "missing" if uid not in answers else "format"
        final = False
        if isinstance(reply, str) and len(reply) <= 64:
            tokens = reply.strip().split()
            if len(tokens) == len(fields) and all(re.fullmatch(r"0|[1-9][0-9]{0,9}", t) for t in tokens):
                target = trace(c["n"], c["x"], c["y"])[-len(fields):]
                actual = tuple(map(int, tokens))
                final = actual[-1] == target[-1]
                verdict = next((f for f, a, b in zip(fields, actual, target) if a != b), "ok")
        items.append(dict(id=uid, first_error=verdict, final_correct=final))
    return dict(manifest=pin, mode=mode, total=len(items), final_correct=sum(t["final_correct"] for t in items),
                counts=dict(Counter(t["first_error"] for t in items)), items=items)
