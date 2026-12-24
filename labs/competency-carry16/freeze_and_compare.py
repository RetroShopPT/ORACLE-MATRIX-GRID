"""Private, read-only holdout selection and actual local FUSION batch comparison.

Call only under the existing worker lease and resource/priority gates. No
model invocation, data admission, route installation, or training. Generated
rows, seed and source manifests remain local, separate from published code.
"""
import hashlib
import json
import math
import os
import random
import statistics
import time
from pathlib import Path
from carry16 import exclusion_key, operand_key, prompt, steps, wrap_lookup
from differential import reference

def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":")).encode()).hexdigest()

def write_once(path,value):
    with path.open("x",encoding="utf-8") as f:
        json.dump(value,f,sort_keys=True,indent=2);f.flush();os.fsync(f.fileno())

def prompts(value):
    if isinstance(value,dict):
        if type(value.get("prompt")) is str:
            yield value["prompt"]
        for x in value.values():
            if isinstance(x,(dict,list)):yield from prompts(x)
    elif isinstance(value,list):
        for x in value:
            if isinstance(x,(dict,list)):yield from prompts(x)

def collect(root, stage):
    lab=root/"oracle-fusion/evolution-lab"
    banks=root/"olie-specialist-c68k-arm64-v1/curriculum42"
    files=[]
    source={"bank":[], "practice":[], "evaluation":[]}
    # The existing pinned bank hash is obtained from the most recent complete
    # V42 audit's actual lineage reports; do not generate or modify a bank.
    prior=lab/"audit-supervision-20261222-22-v42-lineage-regression-pr28.json"
    previous=json.loads(prior.read_bytes())
    lineage=previous["result"]["model_evaluation"]["lineage"]["chain"]
    known=set()
    for item in lineage:
        rp=root/"olie-specialist-c68k-arm64-v1/runs"/item["run"]/"report.json"
        raw=rp.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=item["report_sha256"]:
            raise ValueError("pinned lineage report changed")
        known.add(json.loads(raw)["bank_sha256"])
    seen_banks=set()
    for fp in sorted(banks.glob("bank-*.jsonl")):
        raw=fp.read_bytes();sha=hashlib.sha256(raw).hexdigest();seen_banks.add(sha)
        rows=[json.loads(line) for line in raw.splitlines()]
        q=[r["prompt"] for r in rows]
        source["bank"]+=q
        files.append(dict(kind="bank",name=fp.name,sha256=sha,rows=len(q)))
    if not known or not known<=seen_banks:
        raise ValueError("pinned V42 banks unavailable")
    for fp in sorted(lab.glob("*-practice.json")):
        raw=fp.read_bytes();pack=json.loads(raw)
        if pack.get("practice_only") is not True:
            raise ValueError("invalid practice pack")
        q=[r["prompt"] for r in pack["rows"]]
        source["practice"]+=q
        files.append(dict(kind="practice",name=fp.name,sha256=hashlib.sha256(raw).hexdigest(),rows=len(q)))
    for fp in sorted(set(lab.glob("**/evaluation-only.json")) |
                     set(lab.glob("**/holdout-only.json")) |
                     set(lab.glob("**/holdout-evaluation-only.json"))):
        if stage in fp.parents:continue
        raw=fp.read_bytes();q=list(prompts(json.loads(raw)))
        source["evaluation"]+=q
        files.append(dict(kind="evaluation",name=fp.parent.name+"/"+fp.name,sha256=hashlib.sha256(raw).hexdigest(),rows=len(q)))
    # Require previous V42 frozen 20+20 rows to have been explicitly scanned.
    if not any(x["name"]=="v42-chain-20261222-ic2x3qya/evaluation-only.json" and x["rows"]>=40 for x in files):
        raise ValueError("previous V42 holdout unavailable")
    keys={k for group in source.values() for q in group if (k:=exclusion_key(q)) is not None}
    exact={q for group in source.values() for q in group}
    stats={name:dict(rows=len(group),recognized=sum(exclusion_key(q) is not None for q in group),
                     unique_projected=len({k for q in group if (k:=exclusion_key(q)) is not None}))
           for name,group in source.items()}
    return keys,exact,stats,files

def choose(seed,excluded,exact):
    rng=random.Random(seed)
    selected=[];used=set(excluded)
    # 6 in each of four bins: normal vs high-bit second operand, carry 0 vs 1.
    # All have carry-in one, same family as V42. No labels are learned.
    for high_y in (False,True):
        for carry in (0,1):
            count=0
            for _ in range(10000):
                a=rng.randrange(1,65535)
                cut=65535-a
                b=cut+rng.randrange(0,4) if carry else cut-rng.randrange(1,5)
                if not 0<=b<=65535:continue
                x=a|(rng.randrange(2,65536)<<16)
                y=b|(rng.randrange(1,65536)<<16) if high_y else b
                key=operand_key(x,y,1);q=prompt(x,y,1)
                if key in used or q in exact or steps(x,y,1)[-1]!=carry:continue
                used.add(key)
                selected.append(dict(prompt=q,operands=[x,y,1],answer=str(carry),bin=f"high_y={int(high_y)},carry={carry}"))
                count+=1
                if count==6:break
            if count!=6:raise ValueError("no disjoint carry cases")
    rng.shuffle(selected)
    return selected

def prepare(root,stage,seed,cc):
    keys,exact,stats,files=collect(root,stage)
    rows=choose(seed,keys,exact);cases=[r["operands"] for r in rows]
    if len({operand_key(*x) for x in cases})!=24 or any(operand_key(*x) in keys for x in cases):
        raise ValueError("projected collision")
    refs=reference(cases,cc)
    if any(v!= ",".join(map(str,steps(*c))) or v.rsplit(",",1)[1]!=row["answer"]
           for c,row,v in zip(cases,rows,refs)):
        raise ValueError("C reference mismatch")
    frozen=dict(scope="evaluation_only",admitted=False,seed=seed,rows=rows,holdout_sha256=digest(rows),
                source_stats=stats,source_manifest=files,projected_overlap=0,exact_overlap=0,
                reference_cases=len(refs),training=False,promoted=False)
    write_once(stage/"evaluation-only.json",frozen)
    return frozen

def summary(out,rows):
    if len(out)!=len(rows):raise ValueError("batch cardinality")
    return dict(total=len(rows),answered=sum(r.get("status")=="answered" for r in out),
                correct=sum(r.get("status")=="answered" and r.get("answer")==q["answer"] for r,q in zip(out,rows)),
                unresolved=sum(r.get("status")=="unresolved" for r in out),
                error=sum(r.get("status")=="error" for r in out),
                deferred=sum(r.get("status")=="deferred" for r in out))

def percentile(values,q):
    return sorted(values)[math.ceil(len(values)*q)-1]

def compare(frozen,batch,original,allowed,check,rounds=12):
    rows=frozen["rows"]
    if frozen.get("admitted") is not False or digest(rows)!=frozen["holdout_sha256"]:
        raise ValueError("holdout changed")
    queries=[r["prompt"] for r in rows]
    candidate=wrap_lookup(original)
    paths={"baseline":original,"candidate":candidate}
    durations={k:[] for k in paths};scores={}
    for i in range(rounds):
        for name in (("baseline","candidate") if i%2==0 else ("candidate","baseline")):
            check();t=time.perf_counter_ns()
            answers=batch(queries,allowed=allowed,lookup=paths[name],workers=1)
            elapsed=(time.perf_counter_ns()-t)/1e6
            score=summary(answers,rows)
            if score["deferred"] or score["error"]:raise RuntimeError("batch not completed safely")
            if name in scores and scores[name]!=score:raise ValueError("non-repeatable counts")
            scores[name]=score;durations[name].append(elapsed)
    # Existing successful and unsupported queries retain identical behavior.
    controls=["D0=1234, D1=255. MOVE.B D1,D0. Unsigned D0?",
              "W0=1234, W1=255. add w0,w0,w1. Unsigned W0?",
              "M68K: Add low 16 bits of 1 and 2 with carry-in 2. Return carry-out.",
              "M68K: Add low 32 bits of 1 and 2 with carry-in 1. Return carry-out.",
              "M68K: Add low 16 bits of 1 and 2 with carry-in 1. Return carry-out. extra"]
    check();old=batch(controls,allowed=allowed,lookup=original,workers=1)
    check();new=batch(controls,allowed=allowed,lookup=candidate,workers=1)
    if old!=new or any(r["status"] in ("error","deferred") for r in old):
        raise ValueError("fallback regression")
    denied=batch(queries[:2],allowed=lambda:False,lookup=candidate,workers=1)
    if denied!=[{"status":"deferred"}]*2:raise ValueError("admission regression")
    return dict(holdout_sha256=frozen["holdout_sha256"],unique_cases=len(rows),rounds=rounds,
                repeated_evaluations_per_path=rounds*len(rows),scores=scores,fallback_controls=len(controls),
                denied_controls=len(denied),batch_ms={k:dict(p50=round(statistics.median(v),6),
                    p95=round(percentile(v,.95),6),p99=round(percentile(v,.99),6),samples=len(v)) for k,v in durations.items()},
                mechanism="deterministic_local_batch",model_inference=False,training=False,promoted=False)
