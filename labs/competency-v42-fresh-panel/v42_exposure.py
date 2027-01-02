"""Offline v42 ARM64 audit. No generator imports, execution of input, or model load."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

SPLITS = ("train", "validation", "test")
PATTERNS = {
    "field": r"Extract bits (\d+)\.\.(\d+) inclusive of (\d+) \(LSB=0\)\.",
    "endian": r"Store (\d+) as big endian uint32\. Read bytes 2,3 as little endian uint16 \(zero based\)\.",
    "carry": r"Add low 16 bits of (\d+) and (\d+) with carry-in 1\. Return carry-out\.",
    "rotate": r"Rotate low 16 bits of (\d+) left (\d+) within 16 bits\.",
    "merge": r"Replace bits (\d+)\.\.(\d+) of (\d+) with low nibble of (\d+) \(LSB=0\)\.",
    "branch": r"PC after fetch=(\d+)\. Add signed 8-bit displacement encoded by low byte of (\d+)\. Wrap to 24 bits\.",
    "clock": r"NEO68K clock: (\d+) internal cycles at x([124]), (\d+) fixed bus ticks\. Each base cycle or tick costs 4 units\. Scale internal only\. Total units\?",
    "pipeline": r"For r=(\d+), repeat (\d+) times: r=\(\(r>>1\) XOR (\d+)\) AND 65535\. Final r\?",
    "repair": r"Fix uint32 alignment bug: \((\d+)\+(\d+)\) & (\d+) should round (\d+) UP to multiple of (\d+)\. Return corrected result\.",
    "ring": r"Ring capacity (\d+), one empty slot\. Read index=(\d+) modulo capacity, write index=(\d+) modulo capacity\. Free slots\?",
    "arm64_native": r"W0=(\d+)\. UBFIZ W1,W0,#(\d+),#8\. Unsigned W1\?",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def key(row):
    """Conservative operation inputs. Never match on the answer alone."""
    f = row["family"]
    require(f in PATTERNS and row["domain"] == "arm64", "unsupported scope")
    m = re.fullmatch("ARM64: " + PATTERNS[f], row["prompt"], re.ASCII)
    require(m and all(len(x) <= 10 for x in m.groups()), "unknown format")
    a = tuple(map(int, m.groups()))
    require(max(a) < 2**32, "out of range")
    if f in ("merge", "field"):
        hi, n, x = a[:3]
        require(hi == n+3 and 1 <= n <= 12, "invalid field")
        if f == "field":
            # Keep lower context too, so different inputs with equal answers may differ.
            k = n, x % (2**(hi+1))
            result = k[1] // 2**n
        else:
            d = 2**n
            k = n, x % d, x // (16*d), a[3] % 16
            result = k[1] + (k[2]*16 + k[3])*d
    elif f == "endian":
        k = (a[0] % 65536,)
        result = (k[0] % 256)*256 + k[0]//256
    elif f == "carry":
        k = tuple(sorted(x % 65536 for x in a))
        result = (sum(k)+1)//65536
    elif f in ("rotate", "arm64_native"):
        x, n = a
        require(1 <= n <= 12, "shift outside generator")
        k = x % (256 if f == "arm64_native" else 65536), n
        high, low = divmod(k[0]*2**n, 65536)
        result = low+high if f == "rotate" else k[0]*2**n
    elif f == "branch":
        k = a[0] % 2**24, (a[1]+128) % 256 - 128
        result = sum(k) % 2**24
    elif f == "clock":
        k = a
        result = 4*a[0]//a[1] + 4*a[2]
    elif f == "pipeline":
        x, n, b = a
        require(1 <= n <= 12 and b < 65536, "bad pipeline")
        k = x % 131072, n, b
        result = k[0]
        for _ in range(n):
            result = (result // 2) ^ b
    else:
        if f == "ring":
            size, read, write = a
        else:
            x, inc, mask, original, size = a
            require(x == original and inc == mask == size-1, "bad alignment")
        require(2 <= size <= 4096 and size & (size-1) == 0, "bad size")
        if f == "ring":
            k = size, read % size, write % size
            result = size - 1 - ((write-read) % size)
        else:
            k = size, x
            result = -(-x//size)*size
    require(str(result) == row["answer"], "label divergence: " + f)
    return (f, *k)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(value):
    return sha(json.dumps(value, sort_keys=True, separators=(",", ":")).encode())


def read(path, limit):
    require(not path.is_symlink() and path.is_file(), "missing or linked file")
    with path.open("rb") as stream:
        data = stream.read(limit+1)
    require(len(data) <= limit, "oversize file")
    return data


def batch(lines, report):
    s = report["continuous_shard"]
    g = report["curriculum_generation"]
    require(type(s) is int and 0 <= s < 600 and type(g) is int and 1 <= g <= 10000,
            "unsupported bank")
    require(report["train_shards"] == [s] and report["train"] == report["train_presentations"] == 80
            and report["epochs"] == 1 and report["practice_replay_ids"] == [], "training scope")
    b = {name: [] for name in SPLITS}
    for i in range(100*s, 100*s+100):
        row = json.loads(lines[i])
        split = SPLITS[(i % 100 >= 80) + (i % 100 >= 90)]
        require(row["id"] == f"v42-{g}-{i}" and row["split"] == split, "bad row identity")
        b[split].append(row)
    membership = {k: digest(sorted(r["id"] for r in v)) for k, v in b.items()}
    require(membership == report["batch_split_sha256"] and digest(b) == report["batch_sha256"],
            "bad batch fingerprint")
    return b


def compare(source, target):
    literal = {row["prompt"] for row in source}
    ops = {key(row) for row in source}
    hits = Counter(r["family"] for r in target if key(r) in ops)
    return dict(total=len(target), literal=sum(r["prompt"] in literal for r in target),
                effective=sum(hits.values()), families=dict(hits))


def audit(runs, bank, bank_sha, name, report_sha, revision):
    data = read(Path(bank), 24_000_000)
    require(sha(data) == bank_sha, "bank mismatch")
    lines = data.splitlines()
    require(len(lines) == 60000, "incomplete bank")
    chain, batches, seen = [], [], set()
    expected = scope = None
    for _ in range(32):
        require(isinstance(name, str) and re.fullmatch(r"continuous-[0-9]{6}", name)
                and name not in seen, "invalid run")
        seen.add(name)
        run = Path(runs)/name
        adapter = run/"adapter"
        for path in (run, adapter):
            require(path.is_dir() and not path.is_symlink()
                    and path.resolve().parent == path.parent.resolve(), "bad directory")
        raw = read(run/"report.json", 1_000_000)
        require(sha(raw) == report_sha, "report mismatch")
        r = json.loads(raw)
        require(r["evaluation_scope"] == "v42_project_traces" and r["domain"] == "arm64"
                and r["accepted_experimental"] is True and r["promoted"] is False
                and r["adapter_saved"] is True and r["revision"] == revision
                and r["bank_sha256"] == bank_sha, "bad scope")
        pair = r["model"], r["curriculum_generation"]
        scope = scope or pair
        require(scope == pair and r["continuous_shard"] not in [c["shard"] for c in chain],
                "different model, generation or repeated shard")
        lin = r.get("lineage")
        require(isinstance(lin, dict) and type(lin["schema"]) is int and lin["schema"] == 1,
                "unknown ancestry")
        artifacts = {f: sha(read(adapter/f, 32_000_000))
                     for f in ("adapter_model.safetensors", "adapter_config.json")}
        require(lin["artifacts"] == artifacts and (expected is None or expected == artifacts),
                "bad adapter")
        b = batch(lines, r)
        for group in b.values():
            for row in group:
                key(row)
        batches.append(b)
        chain.append(dict(run=name, shard=r["continuous_shard"], report_sha256=report_sha))
        parent = lin["parent"]
        if lin["mode"] == "fresh":
            require(parent is None and r["prior_experimental"] is False, "bad root")
            break
        require(lin["mode"] == "inherited" and r["prior_experimental"] is True
                and isinstance(parent, dict) and isinstance(parent.get("artifacts"), dict), "bad link")
        name, report_sha, expected = parent["run"], parent["report_sha256"], parent["artifacts"]
    else:
        raise ValueError("depth limit")
    current = batches[0]
    prior = [r for b in batches[1:] for r in b["train"]]
    all_train = prior + current["train"]
    results = {label: {s: compare(rows, current[s]) for s in SPLITS[1:]}
               for label, rows in (("current", current["train"]), ("prior", prior), ("combined", all_train))}
    results["validation_to_test"] = compare(current["validation"], current["test"])
    return dict(chain=chain, labels_checked=100*len(chain), known_training_rows=len(all_train),
                results=results, independent_holdout_established=False, promoted=False)
