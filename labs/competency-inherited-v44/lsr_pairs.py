"""Offline diagnostic for the carry of an immediate one-bit logical word shift.

The caller supplies numerical operands from a verified local generator.
Does not read prompts, select training data or authorise an evaluation.
"""
import hashlib
import json
import random


def require(condition):
    if not condition:
        raise ValueError("invalid LSR diagnostic input")


def digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(raw).hexdigest()


def verify_batch(report, batch):
    """Check all rows, including the other nine families, before projection."""
    shard = report["continuous_shard"]
    require(type(shard) is int and 0 <= shard < 300)
    require(report["train_shards"] == [shard] and report["epochs"] == 1
            and report["train"] == report["train_presentations"] == 80
            and report["practice_replay_ids"] == [])
    require(set(batch) == {"train", "validation", "test"})
    identifiers = set()
    for part, size in (("train", 80), ("validation", 10), ("test", 10)):
        require(len(batch[part]) == size)
        for row in batch[part]:
            require(row["split"] == part and row["domain"] == "m68k"
                    and isinstance(row["id"], str) and row["id"]
                    and row["id"] not in identifiers)
            identifiers.add(row["id"])
    members = {k: digest(sorted(r["id"] for r in v)) for k, v in batch.items()}
    require(members == report["batch_split_sha256"] and digest(batch) == report["batch_sha256"])


def carry(x):
    require(type(x) is int and 0 <= x < 2**32)
    return x % 2


def controls(blocked, count, seed):
    """Both members share the same upper 31 bits. Exclude by entire low word."""
    require(type(count) is int and 0 < count <= 32768 and type(seed) is int)
    taken = set()
    for x in blocked:
        carry(x)
        taken.add((x % 65536) // 2)
    pool = sorted(set(range(32768)) - taken)
    require(len(pool) >= count)
    rng = random.Random(seed)
    result = []
    for half in rng.sample(pool, count):
        x = rng.randrange(65536)*65536 + 2*half
        result.extend((x, x+1))
    rng.shuffle(result)
    return result


def compare(shards, paired):
    """Each shard supplies eight training items, one validation and one test.
    Two controls per shard challenge a constant predictor on that same shard.
    """
    require(len(paired) == 2*len(shards) and len(shards) > 0)
    for x in paired:
        carry(x)
    distinct = set(paired)
    words = {x % 65536 for x in paired}
    require(len(words) == len(paired) and all((x ^ 1) in distinct for x in paired))
    result = dict(shards=len(shards), constant_train=0, validation_hits=0,
                  test_hits=0, paired_hits=0, original_cases=2*len(shards),
                  paired_cases=len(paired), reference_hits=0)
    for rows, base in zip(shards, sorted(x for x in paired if x % 2 == 0)):
        require(len(rows) == 10)
        values = []
        for x, label in rows:
            require(str(carry(x)) == label and x % 65536 not in words)
            values.append(int(label))
        prediction = values[0]
        result["constant_train"] += len(set(values[:8])) == 1
        result["validation_hits"] += prediction == values[8]
        result["test_hits"] += prediction == values[9]
        result["paired_hits"] += sum(prediction == carry(x) for x in (base, base+1))
        result["reference_hits"] += sum(carry(x) == y for x, y in ((base, 0), (base+1, 1)))
    return result
