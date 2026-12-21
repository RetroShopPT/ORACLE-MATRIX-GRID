"""Read-only OLIE split-overlap audit; no model, network or training calls."""
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

SPLITS = ("train", "validation", "test")

def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",",":")).encode()).hexdigest()

def exact(row):
    return row["prompt"]

def operand_key(row):
    """Recognized question + input projection; not equivalence by answer alone."""
    q = re.sub(r"^(MC68000|M68K|ARM64): ", "", row["prompt"], flags=re.I)
    q = q.casefold()
    m = re.fullmatch(r"d0=(\d+), d1=(\d+)\. (.+)\. unsigned d0\?", q)
    if m:
        x,y = map(int,m.group(1,2))
        op = m[3]
        if op == "move.b d1,d0": return ("m68k","move.b-full",x & 0xffffff00,y & 255)
        if op == "move.w d1,d0": return ("m68k","move.w-full",x & 0xffff0000,y & 65535)
        if op == "ext.l d0": return ("m68k","ext.l-full",x & 65535)
        if op in ("swap d0","not.l d0"): return ("m68k",op,x)
        if op in ("add.l d1,d0","sub.l d1,d0","and.l d1,d0","or.l d1,d0","eor.l d1,d0"):
            return ("m68k",op,x,y)
    m = re.fullmatch(r"(move\.b|add\.b|sub\.b|and\.w) d1,d0(?:\. | with )d0=(\d+), d1=(\d+)\. (.+)\?",q)
    if m:
        op,x,y,out = m[1],int(m[2]),int(m[3]),m[4]
        if (op,out)==("move.b","unsigned d0"): return ("m68k","move.b-full",x & 0xffffff00,y & 255)
        if (op,out)==("add.b","carry bit c"): return ("m68k","add.b-c",x&255,y&255)
        if (op,out)==("sub.b","borrow bit c"): return ("m68k","sub.b-c",x&255,y&255)
        if (op,out)==("and.w","low word unsigned"): return ("m68k","and.w-low",x&65535,y&65535)
    m = re.fullmatch(r"(.+) with d0=(\d+)\. (.+)\?",q)
    if m:
        op,x,out=m[1],int(m[2]),m[3]
        masks = {("tst.b d0","negative bit n"):255,("ext.w d0","low word unsigned"):255,
                 ("swap d0","new low word"):0xffff0000,("lsr.w #1,d0","new carry bit"):65535,
                 ("move.l d0,(a0)","first byte at aligned a0"):0xff000000,
                 ("rol.b #1,d0","low byte unsigned"):255}
        if (op,out) in masks: return ("m68k",op,out,x&masks[op,out])
    m = re.fullmatch(r"w0=(\d+), w1=(\d+)\. (.+)\. unsigned w0\?",q)
    if m:
        x,y=map(int,m.group(1,2))
        op=m[3]
        if op=="bfi w0,w1,#0,#8": return ("arm64",op,x&0xffffff00,y&255)
        if op=="bfi w0,w1,#0,#16": return ("arm64",op,x&0xffff0000,y&65535)
        if op=="sxth w0,w0": return ("arm64",op,x&65535)
        if op in ("ror w0,w0,#16","mvn w0,w0"): return ("arm64",op,x)
        if op in ("add w0,w0,w1","sub w0,w0,w1","and w0,w0,w1","orr w0,w0,w1","eor w0,w0,w1"):
            return ("arm64",op,x,y)
    return None

def overlap(source,target):
    """Count target rows that overlap source; report coverage/unknown explicitly."""
    ex={exact(r) for r in source}
    keys={k for r in source if (k:=operand_key(r)) is not None}
    target_keys=[operand_key(r) for r in target]
    hits=[k for k in target_keys if k is not None and k in keys]
    return dict(source_rows=len(source),target_rows=len(target),exact_hits=sum(exact(r) in ex for r in target),
                projected_hits=len(hits),source_recognized=sum(operand_key(r) is not None for r in source),
                target_recognized=sum(k is not None for k in target_keys),
                by_family=dict(Counter(k[1] for k in hits)))

def cross_splits(batch):
    return {f"{a}_to_{b}":overlap(batch[a],batch[b]) for a,b in
            (("train","validation"),("train","test"),("validation","test"))}

def verified_batch(report, generator):
    g=report["curriculum_generation"]
    k=report["continuous_shard"]
    fp,b=generator(g,k,report["domain"])
    splits={s:hashlib.sha256(json.dumps(sorted(r["id"] for r in rows),separators=(",",":")).encode()).hexdigest() for s,rows in b.items()}
    if fp!=report["bank_sha256"] or digest(b)!=report["batch_sha256"] or splits!=report["batch_split_sha256"]:
        raise ValueError("report/batch fingerprint mismatch")
    return b

def run(root,report_path):
    import sys
    sys.path.insert(0,str(root/"olie-technical-v21"))
    import curriculum44
    report=json.loads(report_path.read_bytes())
    if report["evaluation_scope"]!="v44_m68k": raise ValueError("unsupported report scope")
    batch=verified_batch(report,curriculum44.batch)
    g=report["curriculum_generation"]
    bank={s:[] for s in SPLITS}
    for k in range(300):
        _,b=curriculum44.batch(g,k,"m68k")
        for s in SPLITS: bank[s].extend(b[s])
    state=root/"olie-specialist-c68k-arm64-v1"
    lab=root/"oracle-fusion"/"evolution-lab"
    practice={}
    for domain in ("m68k","arm64"):
        p=lab/(domain+"-practice.json")
        if not p.exists(): continue
        pack=json.loads(p.read_bytes())
        if pack.get("practice_only") is not True or pack["domain"]!=domain: raise ValueError("unexpected pack")
        rows=pack["rows"]
        stats={}
        for path in sorted((state/"curriculum42").glob("bank-*.jsonl")):
            source={s:[] for s in SPLITS}
            raw=path.read_bytes()
            for line in raw.splitlines():
                r=json.loads(line)
                if r["domain"]==domain: source[r["split"]].append(r)
            stats[path.name]={"sha256":hashlib.sha256(raw).hexdigest(),
                              "overlap":{s:overlap(source[s],rows) for s in SPLITS}}
        if domain=="m68k": stats["generated_v44"]={s:overlap(bank[s],rows) for s in SPLITS}
        practice[domain]=dict(rows=len(rows),source_scope=pack["source_scope"],banks=stats)
    return dict(candidate=report_path.parent.name,bank_verified=True,prior_experimental=report["prior_experimental"],
                current_batch=cross_splits(batch),generation=g,full_bank=cross_splits(bank),
                practice=practice,limits="Only regenerated V44 and existing V42 files; no claim about base-model pretraining or other curricula. Full-bank overlap is not actual training exposure. Projected keys are conservative, not full semantic equivalence.",
                promoted=False,training=False)

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("report",type=Path)
    args=parser.parse_args()
    print(json.dumps(run(args.root.resolve(),args.report.resolve()),sort_keys=True))
