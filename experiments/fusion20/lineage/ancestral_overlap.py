"""Read-only overlap audit of actual documented adapter ancestry.

Never infer an ancestor by report chronology; never equate a zero count with
independence if lineage or projection coverage is incomplete.
"""
import json
import hashlib
import re
import sys
from pathlib import Path
from collections import Counter, defaultdict

HERE = Path(__file__).resolve().parent
for folder in (HERE.parent / "evolution", HERE.parent / "evolution-lab"):
    if folder.is_dir():
        sys.path.insert(0, str(folder))
from adapter_lineage import parent_record, artifact_record, RUN, SCOPE
from operand_overlap import operand_key, verified_batch

SPLITS = ("train", "validation", "test")
CPUS = "68000|68010|68020|68030|68040|68060"
M68K_OPS = r"(?:add\.l d1,d0|sub\.l d1,d0|and\.l d1,d0|or\.l d1,d0|eor\.l d1,d0|swap d0|move\.b d1,d0|move\.w d1,d0|ext\.l d0|not\.l d0)"
V45_PREFIX = re.compile(rf"neo({CPUS}) ({M68K_OPS}) \(d0=w0, d1=w1\)\. ignore flags\. w0=(\d+), w1=(\d+)\. (.+)")
ARM_OPS = {"add w0,w0,w1","sub w0,w0,w1","and w0,w0,w1","orr w0,w0,w1","eor w0,w0,w1","ror w0,w0,#16","bfi w0,w1,#0,#8","bfi w0,w1,#0,#16","sxth w0,w0","mvn w0,w0"}

def projection(row):
    """Known input projection, never based on the answer or row ID."""
    prompt = row["prompt"].casefold()
    m = V45_PREFIX.fullmatch(prompt)
    if m:
        cpu, op, x, y, rest = m.groups()
        if int(x) >= 2**32 or int(y) >= 2**32:
            return None
        match = re.fullmatch(r"which equivalent arm64 instruction for all inputs\? (.+) return option number\.", rest)
        if match:
            # Operands are irrelevant for the all-inputs task; option order
            # changes the label, not the offered instruction set.
            options = re.findall(r"([1-4])\) (.*?)(?= [1-4]\) |$)", match[1])
            if [n for n,_ in options] != ["1","2","3","4"]:
                return None
            if len({v for _,v in options}) != 4 or any(v not in ARM_OPS for _,v in options):
                return None
            if " ".join(n+") "+v for n,v in options) != match[1]:
                return None
            return ("v45", "select", cpu, op, tuple(sorted(v for _,v in options)))
        match = re.fullmatch(r"after (.+) unsigned w0\?", rest)
        if match and match[1] in ARM_OPS:
            k = operand_key({"prompt":f"W0={x}, W1={y}. {match[1]}. Unsigned W0?"})
            if k is not None:
                return ("v45","execute",cpu,op,k)
        return None
    # Keep domain and exact task parameters, remove only bits never read.
    m = re.fullmatch(r"(c|arm64|m68k): (.+)",prompt)
    if m:
        d,q=m.groups()
        variants = [
            (r"extract bits (\d+)\.\.(\d+) inclusive of (\d+) \(lsb=0\)\.", "field",
             lambda a,b,x:(a,b,x & (((1<<(a-b+1))-1)<<b)) if 0<=b<=a<32 else None),
            (r"store (\d+) as big endian uint32\. read bytes 2,3 as little endian uint16 \(zero based\)\.", "endian", lambda x:(x&65535,)),
            (r"add low 16 bits of (\d+) and (\d+) with carry-in 1\. return carry-out\.", "carry", lambda x,b:(x&65535,b)),
            (r"rotate low 16 bits of (\d+) left (\d+) within 16 bits\.", "rotate", lambda x,n:(x&65535,n)),
            (r"replace bits (\d+)\.\.(\d+) of (\d+) with low nibble of (\d+) \(lsb=0\)\.", "merge",
             lambda a,b,x,y:(a,b,x & ~(15<<b),y&15) if 0<=b<=28 and a==b+3 else None),
            (r"pc after fetch=(\d+)\. add signed 8-bit displacement encoded by low byte of (\d+)\. wrap to 24 bits\.", "branch", lambda x,b:(x&0xffffff,b&255)),
            (r"neo68k clock: (\d+) internal cycles at x(\d+), (\d+) fixed bus ticks\. each base cycle or tick costs 4 units\. scale internal only\. total units\?", "clock",lambda x,n,b:(x,n,b)),
            (r"for r=(\d+), repeat (\d+) times: r=\(\(r>>1\) xor (\d+)\) and 65535\. final r\?", "pipeline",lambda x,n,b:(x,n,b)),
            (r"fix uint32 alignment bug: \((\d+)\+(\d+)\) & (\d+) should round (\d+) up to multiple of (\d+)\. return corrected result\.", "repair",lambda x,a,b,y,n:(x,a,b,y,n)),
            (r"ring capacity (\d+), one empty slot\. read index=(\d+) modulo capacity, write index=(\d+) modulo capacity\. free slots\?", "ring",lambda n,x,b:(n,x%n,b%n) if n>0 else None),
        ]
        if d=="c":
            variants.append((r"uint32_t x=(\d+)u; x \^= x >> (\d+); return x & 255u;","c-native",
                             lambda x,n:(n,x & (255 | ((255<<n)&0xffffffff))) if 0<=n<32 else None))
        if d=="arm64":
            variants.append((r"w0=(\d+)\. ubfiz w1,w0,#(\d+),#8\. unsigned w1\?","arm64-native",
                             lambda x,n:(n,x&255) if 0<=n<=24 else None))
        for pattern,f,transform in variants:
            match=re.fullmatch(pattern,q)
            if match:
                v=transform(*map(int,match.groups()))
                return ("v42",d,f,v) if v is not None else None
    return operand_key(row)

def canonical_label(row,key):
    """Sanity-check projected pairs, not a reference for the model's answer."""
    answer=row.get("answer")
    if answer is None:
        return None
    if key[:2]==("v45","select"):
        m=V45_PREFIX.fullmatch(row["prompt"].casefold())
        options=re.findall(r"([1-4])\) (.*?)(?= [1-4]\) |$)",m[5].removesuffix(" Return option number.".casefold()))
        # Selection string begins with question text, which the regex skips.
        return dict(options).get(str(answer))
    return str(answer).strip()

def count(source, target):
    prompts={r["prompt"] for r in source}
    labels=defaultdict(set)
    for r in source:
        key=projection(r)
        if key is not None:
            labels[key].add(canonical_label(r,key))
    projected=set(labels)
    target_keys=[projection(r) for r in target]
    exact=sum(r["prompt"] in prompts for r in target)
    hits=[k for k in target_keys if k is not None and k in projected]
    union=sum(r["prompt"] in prompts or (k is not None and k in projected) for r,k in zip(target,target_keys))
    conflicts=unknown=0
    for r,k in zip(target,target_keys):
        if k is None or k not in projected:
            continue
        label=canonical_label(r,k)
        if label is None or None in labels[k]:
            unknown+=1
        elif labels[k]!={label}:
            conflicts+=1
    return {"source_rows":len(source),"target_rows":len(target),"exact_hits":exact,
            "projected_label_conflicts":conflicts,"projected_label_unknown":unknown,
            "projected_hits":len(hits),"union_hits":union,
            "source_recognized":sum(projection(r) is not None for r in source),
            "target_recognized":sum(k is not None for k in target_keys),
            "by_family":dict(Counter("/".join(map(str,k[:2])) for k in hits))}

def walk(runs, report, limit=1024):
    """Return documented parents, legacy stops and integrity failures.

    The starting report may be rejected and have no adapter. Every ancestor
    must have been accepted; no attempt is made to reconstruct an unknown link.
    """
    runs=Path(runs)
    p=Path(report)
    current=json.loads(p.read_bytes())
    scope=tuple(current.get(k) for k in SCOPE)
    parents=[]
    seen={p.parent.name}
    for _ in range(limit):
        try:
            if any(v is None for v in scope):
                raise ValueError("missing scope")
            item=current.get("lineage")
            if item is None:
                return parents,"legacy_unknown"
            if not isinstance(item,dict) or type(item.get("schema")) is not int or item["schema"]!=1:
                raise ValueError("invalid schema")
            if current.get("accepted_experimental") is True:
                if item.get("artifacts")!=artifact_record(p.parent/"adapter"):
                    raise ValueError("current artifact mismatch")
            elif item.get("artifacts") is not None:
                raise ValueError("unexpected rejected artifact")
            parent=item.get("parent")
            if item.get("mode")=="fresh" and "parent" in item and parent is None and current.get("prior_experimental") is False:
                return parents,"explicit_fresh_root"
            if item.get("mode")!="inherited" or current.get("prior_experimental") is not True or not isinstance(parent,dict):
                raise ValueError("invalid inherited link")
            run=parent.get("run")
            if not isinstance(run,str) or not RUN.fullmatch(run) or run in seen:
                raise ValueError("invalid or repeated run")
            seen.add(run)
            p=runs/run/"report.json"
            if parent_record(p)!=parent:
                raise ValueError("parent fingerprint mismatch")
            row=json.loads(p.read_bytes())
            if row.get("accepted_experimental") is not True or tuple(row.get(k) for k in SCOPE)!=scope:
                raise ValueError("wrong parent scope or acceptance")
            parents.append((p,row))
            current=row
        except (OSError,ValueError,TypeError,AttributeError,KeyError):
            return parents,"invalid"
    return parents,"depth_limit"

def audit_one(runs, path, generator):
    path=Path(path)
    report=json.loads(path.read_bytes())
    parents,status=walk(runs,path)
    current=verified_batch(report,generator)
    history={s:[] for s in SPLITS}
    for _,row in parents:
        b=verified_batch(row,generator)
        for s in SPLITS:
            history[s].extend(b[s])
    if report.get("practice_replay_ids") or any(r.get("practice_replay_ids") for _,r in parents):
        status="replay_unverified"
    metrics={}
    for s in ("validation","test"):
        present=current["train"]+(current["validation"] if s=="test" else [])
        old_train=history["train"]
        old_eval=history["validation"]+history["test"]
        metrics[s]={"current":count(present,current[s]),"ancestor_train":count(old_train,current[s]),
                    "ancestor_eval":count(old_eval,current[s]),
                    "combined":count(present+old_train+old_eval,current[s])}
    combined=[r["combined"] for r in metrics.values()]
    if any(r["union_hits"] for r in combined):
        result="observed_overlap"
    elif status!="explicit_fresh_root" or any(r["source_rows"]!=r["source_recognized"] or r["target_rows"]!=r["target_recognized"] for r in combined):
        result="unknown"
    else:
        result="no_observed_overlap"
    return {"run":path.parent.name,"domain":report["domain"],"scope":report["evaluation_scope"],
            "candidate_batch_verified":True,"report_sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
            "chain_status":status,"parents_verified":[p.parent.name for p,_ in parents],"metrics":metrics,
            "evaluation_status":result},current,history

def read_only_generator(root):
    # Existing v42 files: verify bytes, never regenerate them or invoke a writer.
    sys.path.insert(0,str(root/"olie-technical-v21"))
    import curriculum44, curriculum45
    from functools import lru_cache
    @lru_cache(maxsize=1)
    def bank42(g):
        path=root/"olie-specialist-c68k-arm64-v1"/"curriculum42"/f"bank-{g:06}.jsonl"
        raw=path.read_bytes()
        return hashlib.sha256(raw).hexdigest(),[json.loads(line) for line in raw.splitlines()]
    def generate(g,k,d):
        if 1<=g<=10000 and d in ("c","arm64","m68k"):
            if not 0<=k<600:
                raise ValueError("shard")
            fp,items=bank42(g)
            rows=items[k*100:(k+1)*100]
            if len(rows)!=100 or any(r["domain"]!=d for r in rows):
                raise ValueError("scope")
            return fp,{s:[r for r in rows if r["split"]==s] for s in SPLITS}
        if 10000<g<1000000 and d=="m68k":
            return curriculum44.batch(g,k,d)
        if 1000000<=g<46000000 and d=="arm64":
            return curriculum45.batch(g,k,d)
        raise ValueError("scope not audited")
    return generate

def main(root,start,end):
    runs=root/"olie-specialist-c68k-arm64-v1"/"runs"
    generator=read_only_generator(root)
    results,practice,errors=[],{},[]
    exposure={d:{s:[] for s in SPLITS} for d in ("m68k","arm64")}
    for i in range(start,end+1):
        p=runs/f"continuous-{i:06d}"/"report.json"
        if not p.is_file():
            continue
        row=json.loads(p.read_bytes())
        if row.get("prior_experimental") is not True or row.get("lineage") is None:
            continue
        try:
            result,current,history=audit_one(runs,p,generator)
            results.append(result)
            if row["domain"] in exposure:
                for s in SPLITS:
                    exposure[row["domain"]][s].extend(current[s]+history[s])
        except (OSError,ValueError,TypeError,KeyError):
            errors.append({"run":p.parent.name,"status":"unverified"})
    for d,groups in exposure.items():
        p=root/"oracle-fusion"/"evolution-lab"/(d+"-practice.json")
        pack=json.loads(p.read_bytes())
        if pack.get("practice_only") is not True or pack.get("domain")!=d:
            raise ValueError("invalid practice pack")
        practice[d]={s:count(list({r["prompt"]:r for r in groups[s]}.values()),pack["rows"]) for s in SPLITS}
    return {"reports":results,"errors":errors,"practice":practice,"archived":False,"training":False,"promoted":False,
            "limits":"Documented immediate ancestor exposure only if chain legacy unknown; projection coverage bounded; no model pretraining or quality inference."}

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    parser.add_argument("start",type=int)
    parser.add_argument("end",type=int)
    parser.add_argument("--out",type=Path)
    a=parser.parse_args()
    result=main(a.root.resolve(),a.start,a.end)
    content=json.dumps(result,sort_keys=True)
    if a.out:
        with a.out.open("x",encoding="utf-8") as f:
            f.write(content+"\n")
    else:
        print(content)
