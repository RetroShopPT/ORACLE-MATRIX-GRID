"""Read-only V45 translation audit: coverage, task overlap and known ancestry.
No model loading, training, data admission, or promotion. Output aggregates only.
"""
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

OPS = {
    "ADD.L D1,D0": "add w0,w0,w1",
    "SUB.L D1,D0": "sub w0,w0,w1",
    "AND.L D1,D0": "and w0,w0,w1",
    "OR.L D1,D0": "orr w0,w0,w1",
    "EOR.L D1,D0": "eor w0,w0,w1",
    "SWAP D0": "ror w0,w0,#16",
    "MOVE.B D1,D0": "bfi w0,w1,#0,#8",
    "MOVE.W D1,D0": "bfi w0,w1,#0,#16",
    "EXT.L D0": "sxth w0,w0",
    "NOT.L D0": "mvn w0,w0",
}
PREFIX = re.compile(r"NEO(?:68000|68010|68020|68030|68040|68060) (.+?) \(D0=w0, D1=w1\)\. Ignore flags\. w0=(0|[1-9][0-9]{0,9}), w1=(0|[1-9][0-9]{0,9})\. (.+)")
MENU = re.compile(r"Which equivalent ARM64 instruction for all inputs\? 1\) (.+?) 2\) (.+?) 3\) (.+?) 4\) (.+?) Return option number\.")
MASK = 0xffffffff
SPLITS = ("train", "validation", "test")
ARTIFACTS = ("adapter_config.json", "adapter_model.safetensors")


def execution(op, x, y):
    """Effective operands plus independent unsigned result calculation."""
    if op in ("ADD.L D1,D0", "AND.L D1,D0", "OR.L D1,D0", "EOR.L D1,D0"):
        a, b = sorted((x, y))
        return (a, b), {"ADD.L D1,D0": x+y, "AND.L D1,D0": x&y,
                        "OR.L D1,D0": x|y, "EOR.L D1,D0": x^y}[op] & MASK
    if op == "SUB.L D1,D0":
        return (x,y), (x-y) % (1<<32)
    if op == "SWAP D0":
        return (x,), int.from_bytes(x.to_bytes(4,"big")[2:] + x.to_bytes(4,"big")[:2],"big")
    if op == "NOT.L D0":
        return (x,), MASK-x
    if op == "EXT.L D0":
        low = x & 65535
        return (low,), (low if low < 32768 else low + 0xffff0000)
    if op in ("MOVE.B D1,D0", "MOVE.W D1,D0"):
        m = 255 if op.startswith("MOVE.B") else 65535
        a, b = x & (MASK ^ m), y & m
        return (a,b), a | b
    raise ValueError("unknown opcode")


def keys(row):
    """Return family, ordered task key, coarse task key. Reject invalid rows."""
    m = PREFIX.fullmatch(row["prompt"])
    if not m or m[1] not in OPS or row.get("domain") != "arm64":
        raise ValueError("unsupported V45 prompt")
    op, x, y, tail = m[1], int(m[2]), int(m[3]), m[4]
    if max(x,y) > MASK:
        raise ValueError("register out of range")
    menu = MENU.fullmatch(tail)
    if menu and row.get("family") == "translate":
        options = menu.groups()
        if len(set(options)) != 4 or any(o not in OPS.values() for o in options) or OPS[op] not in options:
            raise ValueError("invalid options")
        if row.get("answer") != str(options.index(OPS[op])+1):
            raise ValueError("incorrect option label")
        return "translate", (op,options), (op,tuple(sorted(options)))
    if row.get("family") == "execute" and tail == f"After {OPS[op]} unsigned w0?":
        operands, result = execution(op,x,y)
        if row.get("answer") != str(result):
            raise ValueError("incorrect execution label")
        return "execute", (op,operands), (op,operands)
    raise ValueError("family or instruction mismatch")


def overlap(source,target,old_key):
    src = [keys(r) for r in source]
    dst = [keys(r) for r in target]
    exact = {r["prompt"] for r in source}
    ordered = {(k[0],k[1]) for k in src}
    coarse = {(k[0],k[2]) for k in src}
    old = {k for r in source if (k:=old_key(r)) is not None}
    result = {}
    for family in ("translate","execute"):
        subset = [(r,k) for r,k in zip(target,dst) if k[0]==family]
        result[family] = dict(rows=len(subset), exact=sum(r["prompt"] in exact for r,k in subset),
            ordered=sum((k[0],k[1]) in ordered for r,k in subset),
            coarse=sum((k[0],k[2]) in coarse for r,k in subset),
            old_recognized=sum(old_key(r) is not None for r,k in subset),
            old_hits=sum(old_key(r) is not None and old_key(r) in old for r,k in subset),
            new_recognized=len(subset))
    return dict(source_rows=len(source),source_old_recognized=sum(old_key(r) is not None for r in source),
        source_new_recognized=len(src),families=result)


def sha(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("absent or symlinked file")
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):
            h.update(chunk)
    return h.hexdigest()


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def verified_batch(r,generator):
    fp,b=generator(r["curriculum_generation"],r["continuous_shard"],r["domain"])
    splits={s:digest(sorted(x["id"] for x in b[s])) for s in SPLITS}
    if set(b)!=set(SPLITS) or fp!=r["bank_sha256"] or digest(b)!=r["batch_sha256"] or splits!=r["batch_split_sha256"]:
        raise ValueError("batch fingerprint mismatch")
    if [len(b[s]) for s in SPLITS]!=[80,10,10]:
        raise ValueError("unexpected batch counts")
    ids=set()
    for s in SPLITS:
        for row in b[s]:
            if row["split"]!=s or row["id"] in ids:
                raise ValueError("split identity mismatch")
            ids.add(row["id"])
            keys(row)
    if r.get("train")!=80 or r.get("train_shards")!=[r["continuous_shard"]] or r.get("train_presentations")!=80 or r.get("epochs")!=1:
        raise ValueError("unexpected actual training scope")
    return b


def audit(runs,name,expected_sha,revision,generator,old_key):
    runs=Path(runs)
    chain=[]; batches=[]; visited=set(); shards=set(); expected_artifacts=None; model=None; bank=None
    for _ in range(32):
        if not isinstance(name,str) or not re.fullmatch(r"continuous-[0-9]{6}",name) or name in visited:
            raise ValueError("invalid or cyclic run")
        visited.add(name)
        path=runs/name
        if path.is_symlink() or not path.is_dir() or path.resolve().parent!=runs.resolve():
            raise ValueError("invalid directory")
        report_path=path/"report.json"
        if sha(report_path)!=expected_sha:
            raise ValueError("report fingerprint mismatch")
        r=json.loads(report_path.read_bytes())
        if not (r.get("revision")==revision and r.get("evaluation_scope")=="v45_translate" and r.get("domain")=="arm64"
                and r.get("accepted_experimental") is True and r.get("promoted") is False
                and r.get("adapter_saved") is True and r.get("practice_replay_ids")==[]):
            raise ValueError("unsupported experiment")
        model=model or r["model"]; bank=bank or r["bank_sha256"]
        if r["model"]!=model or r["bank_sha256"]!=bank or r["continuous_shard"] in shards:
            raise ValueError("model/bank/shard mismatch")
        shards.add(r["continuous_shard"])
        adapter=path/"adapter"
        if adapter.is_symlink() or not adapter.is_dir():
            raise ValueError("invalid adapter")
        artifacts={a:sha(adapter/a) for a in ARTIFACTS}
        if expected_artifacts is not None and artifacts!=expected_artifacts:
            raise ValueError("parent artifact mismatch")
        lin=r.get("lineage")
        if lin is not None and (lin.get("schema")!=1 or artifacts!=lin.get("artifacts")):
            raise ValueError("lineage artifact mismatch")
        batches.append(verified_batch(r,generator))
        chain.append(dict(run=name,report_sha256=expected_sha,shard=r["continuous_shard"],
                          inherited=r.get("prior_experimental"),artifacts_verified=lin is not None or expected_artifacts is not None))
        if r.get("prior_experimental") is False:
            if lin is not None and (lin.get("mode")!="fresh" or lin.get("parent") is not None):
                raise ValueError("inconsistent fresh run")
            status="known_lineage_complete" if chain[-1]["artifacts_verified"] else "blocked_missing_artifact_provenance"
            break
        if r.get("prior_experimental") is not True:
            raise ValueError("unknown inheritance flag")
        if lin is None:
            status="blocked_missing_ancestor_provenance"
            break
        if lin.get("mode")!="inherited":
            raise ValueError("inconsistent inheritance")
        p=lin["parent"]
        name,expected_sha,expected_artifacts=p["run"],p["report_sha256"],p["artifacts"]
    else:
        raise ValueError("ancestry depth limit")
    child=batches[0]
    prior=[r for b in batches[1:] for r in b["train"]]
    all_train=child["train"]+prior
    results={label:{s:overlap(source,child[s],old_key) for s in ("validation","test")}
             for label,source in (("current_train",child["train"]),("known_prior_train",prior),("all_known_train",all_train))}
    results["validation_to_test"]=overlap(child["validation"],child["test"],old_key)
    return dict(status=status,chain=chain,known_training_rows=len(all_train),
        known_training_unique_ids=len({r["id"] for r in all_train}),
        results=results,model_evaluation=False,training=False,promoted=False,
        scope_limit="Coarse menu equivalence is repeated task structure, not literal leakage or proof of memorization. Known ancestry is not base-model exposure. No model accuracy inferred.")


if __name__=="__main__":
    import argparse
    import sys
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path);p.add_argument("candidate");p.add_argument("report_sha");p.add_argument("revision")
    a=p.parse_args()
    sys.path[:0]=[str(a.root/"olie-technical-v21"),str(a.root/"oracle-fusion/evolution-lab")]
    import curriculum45
    from operand_overlap import operand_key
    print(json.dumps(audit(a.root/"olie-specialist-c68k-arm64-v1/runs",a.candidate,a.report_sha,a.revision,curriculum45.batch,operand_key),sort_keys=True))
