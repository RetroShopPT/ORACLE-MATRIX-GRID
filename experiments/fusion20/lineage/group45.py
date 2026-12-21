"""Pre-register a projection-disjoint, source-operation-grouped ARM64 trial.

Isolated from OLIE's live generator. No model load, no training or ingestion.
A fresh adapter is required for subsequent claims about this split.
"""
import argparse
import hashlib
import json
import random
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path
from ancestral_overlap import projection, count, canonical_label, walk, read_only_generator, verified_batch

HERE=Path(__file__).resolve().parent
SPLITS=("train","validation","test")
CPUS=(68000,68010,68020,68030,68040,68060)
OPS=(
    ("ADD.L D1,D0","add w0,w0,w1"),
    ("SUB.L D1,D0","sub w0,w0,w1"),
    ("AND.L D1,D0","and w0,w0,w1"),
    ("OR.L D1,D0","orr w0,w0,w1"),
    ("EOR.L D1,D0","eor w0,w0,w1"),
    ("SWAP D0","ror w0,w0,#16"),
    ("MOVE.B D1,D0","bfi w0,w1,#0,#8"),
    ("MOVE.W D1,D0","bfi w0,w1,#0,#16"),
    ("EXT.L D0","sxth w0,w0"),
    ("NOT.L D0","mvn w0,w0"),
)
# Fixed before measuring model output, with all variants of a target operation
# reserved together across CPU, menu, operands and question form.
GROUPS={"train":(0,2,3,5,6,9),"validation":(1,7),"test":(4,8)}
SEED=202612210505
MASK=0xffffffff
EDGES=(0,1,127,128,255,256,32767,32768,65535,65536,0x7fffffff,0x80000000,MASK)

def stable(value):
    return json.dumps(value,ensure_ascii=True,sort_keys=True,separators=(",",":")).encode()
def digest(value):
    return hashlib.sha256(stable(value)).hexdigest()
def file_sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def expected(i,x,y):
    # Independent reference executable below checks this generator.
    return (x+y,x-y,x&y,x|y,x^y,(x<<16)|(x>>16),
            (x&0xffffff00)|(y&255),(x&0xffff0000)|(y&65535),
            (x&65535)-65536 if x&32768 else x&65535,~x)[i]&MASK

def group(row):
    k=projection(row)
    if k is None or k[0]!="v45":
        raise ValueError("unrecognized v45 prompt")
    return k[3]

def keys(row):
    k=projection(row)
    if k is None:
        return set()
    # Numeric execution is audited also without the CPU and M68K prefix.
    return {k,k[4]} if k[:2]==("v45","execute") else {k}

def reference_index(rows):
    prompts=set(); projected=set(); unknown=0; total=0
    for r in rows:
        total+=1; prompts.add(r["prompt"])
        ks=keys(r)
        if not ks:unknown+=1
        projected.update(ks)
    return prompts,projected,{"rows":total,"unknown":unknown}

def exposure(rows,index):
    prompts,projected,_=index
    return {"rows":len(rows),"exact":sum(r["prompt"] in prompts for r in rows),
            "projected":sum(bool(keys(r)&projected) for r in rows),"unrecognized":sum(not keys(r) for r in rows)}

def make_row(i,kind,cpu,x,y,rng,j):
    src,asm=OPS[i]
    prefix=f"NEO{cpu} {src} (D0=w0, D1=w1). Ignore flags. w0={x}, w1={y}."
    if kind=="select":
        # Novel option sets vs legacy offset pattern (0,1,3,7). Both variants
        # of each CPU/op share a semantic key; order and unused inputs vary.
        opts=[(i+n)%10 for n in (0,2,4,8)]
        rng.shuffle(opts)
        menu=" ".join(f"{n+1}) {OPS[k][1]}" for n,k in enumerate(opts))
        p=f"{prefix} Which equivalent ARM64 instruction for all inputs? {menu} Return option number."
        answer=opts.index(i)+1
    else:
        p=f"{prefix} After {asm} unsigned w0?"
        answer=expected(i,x,y)
    return dict(id=f"group45-{i:02}-{j:02}",domain="arm64",family=kind,prompt=p,answer=str(answer))

def make_pool(exclude,seed=SEED):
    rng=random.Random(seed)
    rows=[]
    for i in range(len(OPS)):
        seen=set(); group_rows=[]
        for cpu in CPUS:
            for _ in range(2):
                r=make_row(i,"select",cpu,rng.getrandbits(32),rng.getrandbits(32),rng,len(group_rows))
                if exposure([r],exclude)["projected"] or exposure([r],exclude)["exact"]:
                    raise ValueError("selection task already exposed")
                group_rows.append(r)
        for j in range(8):
            # Four boundary probes and four randomly chosen probes. If an
            # input collides with known exposure, reject it deterministically.
            for attempt in range(2000):
                if attempt==0 and j<4:
                    x=EDGES[(i+j*3)%len(EDGES)];y=EDGES[(i*3+j*5)%len(EDGES)]
                else:x,y=rng.getrandbits(32),rng.getrandbits(32)
                r=make_row(i,"execute",CPUS[(i+j)%6],x,y,rng,len(group_rows))
                k=projection(r)
                if k is None or keys(r)&seen or exposure([r],exclude)["projected"] or exposure([r],exclude)["exact"]:
                    continue
                seen.update(keys(r));group_rows.append(r);break
            else:raise ValueError("cannot find projection-disjoint input")
        rows.extend(group_rows)
    if len({r["prompt"] for r in rows})!=200 or len({r["id"] for r in rows})!=200:
        raise ValueError("duplicate exact row")
    return rows

def split_rows(rows,seed=SEED):
    # Baseline: row-wise 60/20/20 for each operation. Same pool and volumes
    # as grouped proposal, to isolate the assignment rule.
    rng=random.Random(seed+1)
    baseline={s:[] for s in SPLITS};grouped={s:[] for s in SPLITS}
    for i,op in enumerate(OPS):
        batch=[r for r in rows if group(r)==op[0].lower()]
        if len(batch)!=20:raise ValueError("wrong group volume")
        rng.shuffle(batch)
        for s,subset in zip(SPLITS,(batch[:12],batch[12:16],batch[16:])):
            baseline[s].extend(subset)
        dst=next(s for s in SPLITS if i in GROUPS[s])
        grouped[dst].extend(batch)
    return baseline,grouped

def cross(split):
    metrics={}
    for s,src in (("validation",split["train"]),("test",split["train"]+split["validation"])):
        target=split[s]
        known={group(r) for r in src}
        metrics[s]={"projection":count(src,target),"group_hits":sum(group(r) in known for r in target),
                    "numeric_projection":exposure(target,reference_index(src))["projected"]}
    return metrics

def unique(split):
    result={s:[] for s in SPLITS}
    for s in SPLITS:
        labels={}
        for r in split[s]:
            k=projection(r)
            label=canonical_label(r,k)
            if k in labels:
                if label!=labels[k]:raise ValueError("conflicting projection labels")
                continue
            labels[k]=label
            result[s].append(r)
    return result

def validate(split):
    if set(split)!=set(SPLITS):raise ValueError("split names")
    expected_groups={s:{OPS[i][0].lower() for i in GROUPS[s]} for s in SPLITS}
    ids=set();prompts=set();all_keys=set()
    for s in SPLITS:
        rows=split[s]
        if len(rows)!=14*len(GROUPS[s]) or {group(r) for r in rows}!=expected_groups[s]:
            raise ValueError("group or count mismatch")
        if len({projection(r) for r in rows})!=len(rows):
            raise ValueError("duplicate projected row")
        for r in rows:
            if r["id"] in ids or r["prompt"] in prompts or keys(r)&all_keys:
                raise ValueError("cross or within projection collision")
            ids.add(r["id"]);prompts.add(r["prompt"]);all_keys.update(keys(r))
    m=cross(split)
    if any(v["group_hits"] or v["projection"]["union_hits"] or v["numeric_projection"] for v in m.values()):
        raise ValueError("cross-split exposure")
    return m

def c_reference(root,pool):
    candidates=list((root/"toolchains").glob("llvm-mingw-*/bin/clang.exe"))
    if len(candidates)!=1:raise ValueError("expected one installed compiler")
    rng=random.Random(SEED+2)
    pairs={(x,y) for x in EDGES for y in EDGES}
    pairs.update((rng.getrandbits(32),rng.getrandbits(32)) for _ in range(128))
    pattern=re.compile(r"w0=(\d+), w1=(\d+)\.")
    pairs.update(tuple(map(int,pattern.search(r["prompt"]).groups())) for r in pool)
    pairs=sorted(pairs)
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        exe=Path(tmp)/"ref45.exe"
        subprocess.run([str(candidates[0]),"-std=c11","-O2","-Wall","-Wextra","-Werror",
                        str(HERE/"reference_group45.c"),"-o",str(exe)],check=True,timeout=30)
        raw=subprocess.check_output([str(exe)],input="".join(f"{x} {y}\n" for x,y in pairs).encode(),timeout=15)
    values=[tuple(map(int,l.split())) for l in raw.decode().splitlines()]
    if len(values)!=len(pairs) or any(len(l)!=20 for l in values):
        raise ValueError("reference output count")
    witnesses=set(); lookup={}
    for (x,y),vals in zip(pairs,values):
        lookup[x,y]=vals
        for i in range(10):
            if vals[i]!=vals[10+i] or vals[i]!=expected(i,x,y):
                raise ValueError("reference equality failed")
            for j in range(10):
                if vals[i]!=vals[10+j]:witnesses.add((i,j))
    selection=numeric=0
    for r in pool:
        i=next(i for i,op in enumerate(OPS) if op[0].lower()==group(r))
        x,y=map(int,pattern.search(r["prompt"]).groups())
        if r["family"]=="execute":
            if str(lookup[x,y][i])!=r["answer"]:raise ValueError("numeric label mismatch")
            numeric+=1
        else:
            k=projection(r);want=canonical_label(r,k)
            if want!=OPS[i][1]:raise ValueError("selection label mismatch")
            for asm in k[4]:
                j=next(j for j,op in enumerate(OPS) if op[1]==asm)
                if j!=i and (i,j) not in witnesses:
                    raise ValueError("missing distractor counterexample")
            selection+=1
    return {"input_pairs":len(pairs),"paired_operation_checks":len(pairs)*10,
            "distractor_pairs_with_counterexample":len(witnesses),"selection_labels":selection,
            "numeric_labels":numeric,"compiler":"installed LLVM/Clang, C11"}

def write_pack(out,split,manifest):
    if out.exists():raise FileExistsError(out)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage=Path(tmp)/"pack";stage.mkdir()
        hashes={}
        for s,rows in split.items():
            raw=b"".join(stable(r)+b"\n" for r in rows)
            p=stage/(s+".jsonl");p.write_bytes(raw)
            hashes[s]=file_sha(p)
        manifest=dict(manifest,split_sha256=hashes)
        (stage/"manifest.json").write_bytes(stable(manifest)+b"\n")
        verify_pack(stage)
        stage.rename(out)
    return manifest

def verify_pack(out):
    manifest=json.loads((out/"manifest.json").read_bytes())
    if manifest.get("schema")!=1 or manifest.get("seed")!=SEED or manifest.get("groups")!={s:list(v) for s,v in GROUPS.items()}:
        raise ValueError("preregistration policy mismatch")
    if manifest.get("generator_sha256")!=file_sha(__file__) or manifest.get("reference_sha256")!=file_sha(HERE/"reference_group45.c"):
        raise ValueError("generator or reference changed")
    split={}
    for s in SPLITS:
        p=out/(s+".jsonl")
        if file_sha(p)!=manifest["split_sha256"][s]:raise ValueError("manifest hash mismatch")
        split[s]=[json.loads(l) for l in p.read_bytes().splitlines()]
    validate(split)
    return manifest

def run(root,out):
    if not __debug__:raise RuntimeError("assertions required")
    if out.exists():raise FileExistsError(out)
    lab=root/"oracle-fusion"/"evolution-lab"
    if (lab/"PAUSE").exists():raise RuntimeError("paused")
    generator=read_only_generator(root)
    # Full legacy generation: potential exposure, not all actually trained.
    legacy_index=reference_index(r for k in range(300) for rows in generator(1000000,k,"arm64")[1].values() for r in rows)
    # Inspect the newly accepted candidate, not previously audited candidates.
    runs=root/"olie-specialist-c68k-arm64-v1"/"runs"
    rp=runs/"continuous-000372"/"report.json"
    r=json.loads(rp.read_bytes());parents,chain=walk(runs,rp)
    rrows=[x for rows in verified_batch(r,generator).values() for x in rows]
    for _,pr in parents:
        rrows.extend(x for rows in verified_batch(pr,generator).values() for x in rows)
    candidate_index=reference_index(rrows)
    practice=[]
    for domain in ("m68k","arm64"):
        p=lab/(domain+"-practice.json");pack=json.loads(p.read_bytes())
        if pack.get("practice_only") is not True:raise ValueError("practice flag")
        practice.extend(pack["rows"])
    practice_index=reference_index(practice)
    exclude=(legacy_index[0]|candidate_index[0]|practice_index[0],
             legacy_index[1]|candidate_index[1]|practice_index[1],{})
    pool=make_pool(exclude)
    baseline,grouped=split_rows(pool)
    baseline_stats=cross(baseline);raw_stats=cross(grouped)
    proposal=unique(grouped)
    checked=validate(proposal)
    reference=c_reference(root,pool)
    all_rows=[r for s in SPLITS for r in proposal[s]]
    audits={}
    for name,index in (("legacy_catalog",legacy_index),("documented_candidate_chain",candidate_index),("practice",practice_index)):
        audits[name]=dict(source_rows=index[2]["rows"],source_unrecognized=index[2]["unknown"],**exposure(all_rows,index))
    # Exposure counts are against fixed known sources, not unknown ancestors.
    for a in audits.values():
        if a["exact"] or a["projected"] or a["unrecognized"]:raise ValueError("exposure check failure")
    manifest={"schema":1,"seed":SEED,"groups":{s:list(v) for s,v in GROUPS.items()},
              "group_policy":"M68K source operation, across CPU and question form",
              "raw_pool_sha256":digest(pool), "counts":{s:len(proposal[s]) for s in SPLITS},
              "generator_sha256":file_sha(__file__),"reference_sha256":file_sha(HERE/"reference_group45.c"),
              "raw_baseline":baseline_stats,"raw_grouped":raw_stats,"final_grouped":checked,
              "reference":reference,"exposure_audit":audits,
              "candidate_chain_status":chain,"candidate_parent_count":len(parents),
              "candidate_accepted":r["accepted_experimental"],"candidate_report_sha256":file_sha(rp),
              "protocol":{"fresh_adapter_required":True,"train_file_only":"train.jsonl",
                          "validation_only_for_candidate_selection":True,"test_once_after_configuration_frozen":True,
                          "same_prompt_order_and_decoding_for_base_and_candidate":True,
                          "no_automatic_promotion":True,"no_execution_yet":True},
              "training":False,"promoted":False,"practice_archived":False,
              "limits":"Known v45 catalogue and explicit candidate ancestry only; new menu does not make old operation novel; incomplete legacy history and base pretraining unknown."}
    return write_pack(out,proposal,manifest)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path);p.add_argument("out",type=Path)
    p.add_argument("--verify-only",action="store_true")
    a=p.parse_args()
    result=verify_pack(a.out) if a.verify_only else run(a.root.resolve(),a.out.resolve())
    print(json.dumps(result,sort_keys=True))
