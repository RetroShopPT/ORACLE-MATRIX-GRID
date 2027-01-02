"""Read-only qualification of inherited C++ numerical v42 adapters and XOR transfer."""
import json
import random
import re
from collections import Counter
from pathlib import Path
from v42_exposure import batch, read, sha, digest, require
from v42_fresh_panel import canonical

PATTERN = re.compile(r"CPP: std::popcount\(uint32_t\((\d+)\) \^ (\d+)u\) \?", re.ASCII)


def xor_mask(row):
    m = PATTERN.fullmatch(row["prompt"])
    require(row["domain"] == "cpp" and row["family"] == "cpp_native" and m is not None, "unknown native exercise")
    a,b = map(int,m.groups())
    require(max(a,b) < 2**32, "uint32 range")
    mask=a^b
    require(row["answer"] == str(mask.bit_count()), "popcount label mismatch")
    return "cpp_native",mask


def key(row):
    if row["family"] == "cpp_native":
        return xor_mask(row)
    require(row["domain"] == "cpp", "unexpected domain in lineage")
    k = canonical(row)
    require(k is not None,"unknown exercise")
    return k


def qualify(runs, bank, bank_sha, name, report_sha, revision):
    data=read(Path(bank),24_000_000)
    require(sha(data)==bank_sha,"bank hash")
    lines=data.splitlines()
    require(len(lines)==60000,"bank size")
    chain=[]; batches=[]; visited=set(); expected=None
    for _ in range(32):
        require(re.fullmatch(r"continuous-[0-9]{6}",name) and name not in visited,"bad lineage")
        visited.add(name)
        run=Path(runs)/name; adapter=run/"adapter"
        for path in (run,adapter):
            require(path.is_dir() and not path.is_symlink() and path.resolve().parent==path.parent.resolve(),"linked dir")
        raw=read(run/"report.json",1_000_000)
        require(sha(raw)==report_sha,"report hash")
        r=json.loads(raw)
        require(r["domain"]=="cpp" and r["evaluation_scope"]=="v42_project_traces" and r["model"]=="Qwen2.5-Coder-1.5B-Instruct"
                and r["revision"]==revision and r["bank_sha256"]==bank_sha and r["accepted_experimental"] is True
                and r["promoted"] is False and r["adapter_saved"] is True, "scope")
        b=batch(lines,r)
        require(r["continuous_shard"] not in [c["shard"] for c in chain],"duplicate shard")
        for group in b.values():
            for row in group:key(row)
        lineage=r["lineage"]
        require(type(lineage["schema"]) is int and lineage["schema"]==1,"unsupported lineage")
        hashes={f:sha(read(adapter/f,32_000_000)) for f in ("adapter_model.safetensors","adapter_config.json")}
        require(hashes==lineage["artifacts"] and (expected is None or expected==hashes),"adapter hash")
        chain.append(dict(run=name,shard=r["continuous_shard"],report_sha256=report_sha,artifacts=hashes,mode=lineage["mode"]))
        batches.append(b)
        parent=lineage["parent"]
        if lineage["mode"]=="fresh":
            require(parent is None and r["prior_experimental"] is False,"bad root")
            break
        require(lineage["mode"]=="inherited" and r["prior_experimental"] is True and isinstance(parent,dict),"bad link")
        name,report_sha,expected=parent["run"],parent["report_sha256"],parent["artifacts"]
    else: raise ValueError("depth limit")
    train=[r for b in batches for r in b["train"]]
    inputs={key(r) for r in train}
    overlaps={s:dict(total=len(batches[0][s]),hits=sum(key(r) in inputs for r in batches[0][s])) for s in ("validation","test")}
    return dict(chain=chain,known_training_rows=len(train),unique_training_keys=len(inputs),
                native_train_rows=sum(r["family"]=="cpp_native" for r in train),
                labels_checked=sum(len(rows) for b in batches for rows in b.values()),overlap=overlaps)


def row(a,b):
    return dict(domain="cpp",family="cpp_native",prompt=f"CPP: std::popcount(uint32_t({a}) ^ {b}u) ?",answer=str((a^b).bit_count()),operands=[a,b])


def proposals(seed=814,pairs=96):
    rng=random.Random(seed)
    for _ in range(pairs):
        a,b=rng.randrange(250000,900000),rng.randrange(65536)
        for _ in range(1000):
            delta=rng.randrange(1,65536)
            if 250000<=a^delta<900000:break
        else: raise ValueError("no second representation")
        yield row(a,b)
        yield row(a^delta,b^delta)


def select(bank_rows, practice, seed=814, pairs=12):
    require(type(pairs) is int and 1<=pairs<=32,"size")
    seen=set()
    for r in bank_rows:
        if r["family"]=="cpp_native":seen.add(xor_mask(r))
    for r in practice:
        if PATTERN.fullmatch(r["prompt"]):seen.add(xor_mask(dict(r,domain="cpp",family="cpp_native")))
    pool=list(proposals(seed));panel=[]
    for i in range(0,len(pool),2):
        a,b=pool[i:i+2];k=xor_mask(a)
        require(k==xor_mask(b) and a["prompt"]!=b["prompt"],"pair invariant")
        if k not in seen:
            panel.extend((a,b));seen.add(k)
            if len(panel)==2*pairs:return panel
    raise ValueError("insufficient disjoint masks")


def score(panel, results):
    require(len(panel)%2==0 and len(panel)>0,"pair size")
    require(len(results)==len(panel),"result count")
    counts=Counter(dict.fromkeys(("n","parent","candidate","parent_invalid","candidate_invalid","wins","losses","masks","parent_both","candidate_both","parent_consistent","candidate_consistent"),0))
    seen=set()
    def parse(s):
        return int(s.strip()) if type(s) is str and re.fullmatch(r"[0-9]{1,2}",s.strip(),re.ASCII) and int(s.strip())<=32 else None
    for i in range(0,len(panel),2):
        a,b=panel[i:i+2];k=xor_mask(a)
        require(k==xor_mask(b) and k not in seen and a["prompt"]!=b["prompt"],"duplicate mask")
        seen.add(k);truth=int(a["answer"])
        outputs=[]
        for j,(idx,p,c) in enumerate(results[i:i+2]):
            require(idx==i+j,"order")
            p,c=parse(p),parse(c)
            x,y=p==truth,c==truth
            outputs.append((p,c))
            counts.update(dict(n=1,parent=int(x),candidate=int(y),parent_invalid=int(p is None),candidate_invalid=int(c is None),wins=int(y and not x),losses=int(x and not y)))
        counts.update(dict(masks=1,parent_both=int(all(o[0]==truth for o in outputs)),candidate_both=int(all(o[1]==truth for o in outputs)),
                     parent_consistent=int(outputs[0][0] is not None and outputs[0][0]==outputs[1][0]),
                     candidate_consistent=int(outputs[0][1] is not None and outputs[0][1]==outputs[1][1])))
    return dict(counts)
