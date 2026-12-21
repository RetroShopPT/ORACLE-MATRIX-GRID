"""Create a new operation-group curriculum for checkpointed QLoRA.

Only local synthetic data. Prior held-out rows are used solely as a private
deduplication index, never as training or model evaluation inputs.
"""
import argparse
import json
import random
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import group45 as g
import trial45 as old
import qlora_recovery45 as micro

SEED=202612210729

def pool(exclude):
    rng=random.Random(SEED);rows=[]
    for i,(src,asm) in enumerate(g.OPS):
        batch=[];seen=set()
        for cpu in g.CPUS:
            for j in range(2):
                opts=[(i+n)%10 for n in (0,1,4,6)]
                rng.shuffle(opts)
                menu=" ".join(f"{n+1}) {g.OPS[k][1]}" for n,k in enumerate(opts))
                x,y=rng.getrandbits(32),rng.getrandbits(32)
                prompt=f"NEO{cpu} {src} (D0=w0, D1=w1). Ignore flags. w0={x}, w1={y}. Which equivalent ARM64 instruction for all inputs? {menu} Return option number."
                r=dict(id=f"resume45-{i:02}-{len(batch):02}",domain="arm64",family="select",prompt=prompt,answer=str(opts.index(i)+1))
                if g.exposure([r],exclude)["projected"] or g.exposure([r],exclude)["exact"]:raise ValueError("previous menu exposed")
                batch.append(r)
        for j in range(8):
            for attempt in range(2000):
                r=g.make_row(i,"execute",g.CPUS[(i+j)%6],rng.getrandbits(32),rng.getrandbits(32),rng,len(batch))
                r["id"]=f"resume45-{i:02}-{len(batch):02}"
                ks=g.keys(r)
                if ks and not ks&seen and not g.exposure([r],exclude)["projected"] and not g.exposure([r],exclude)["exact"]:
                    seen.update(ks);batch.append(r);break
            else:raise ValueError("cannot find fresh input")
        rows.extend(batch)
    if len({r["prompt"] for r in rows})!=200 or len({r["id"] for r in rows})!=200:raise ValueError("duplicate pool")
    return rows

def prepare(root,out):
    rt=old.Runtime(root);rt.priority()
    if out.exists():raise FileExistsError(out)
    out.mkdir()
    original=HERE.parent/"group45-preregister-20261221-0505"
    before=HERE.parent/"group45-protocol-20261221-0505.json"
    previous=json.loads(before.read_bytes())
    original_manifest=old.verified_json(original/"manifest.json",previous["manifest_sha256"])
    index_prior=g.reference_index(r for s in g.SPLITS for r in old.load_split(original,original_manifest,s))
    generator=g.read_only_generator(root)
    legacy=g.reference_index(r for k in range(300) for rs in generator(1000000,k,"arm64")[1].values() for r in rs)
    runs=root/"olie-specialist-c68k-arm64-v1/runs"
    rp=runs/"continuous-000372/report.json"
    report=json.loads(rp.read_bytes());parents,chain=g.walk(runs,rp)
    candidate=g.reference_index(r for pr in [report]+[p for _,p in parents] for rs in g.verified_batch(pr,generator).values() for r in rs)
    lab=root/"oracle-fusion/evolution-lab"
    practice=[]
    for d in ("arm64","m68k"):
        p=json.loads((lab/(d+"-practice.json")).read_bytes())
        if p.get("practice_only") is not True:raise ValueError("practice flag")
        practice.extend(p["rows"])
    indexes={"prior_pack":index_prior,"legacy_catalog":legacy,"documented_candidate_chain":candidate,"practice":g.reference_index(practice)}
    exclude=(set.union(*(v[0] for v in indexes.values())),set.union(*(v[1] for v in indexes.values())),{})
    raw=pool(exclude);base,grouped=g.split_rows(raw,SEED);proposal=g.unique(grouped)
    cross=g.validate(proposal);reference=g.c_reference(root,raw)
    rows=[r for s in g.SPLITS for r in proposal[s]]
    audits={k:dict(source_rows=v[2]["rows"],**g.exposure(rows,v)) for k,v in indexes.items()}
    if any(v["exact"] or v["projected"] or v["unrecognized"] for v in audits.values()):raise ValueError("exposure")
    manifest={"schema":1,"seed":g.SEED,"generation_seed":SEED,"groups":{s:list(v) for s,v in g.GROUPS.items()},
      "counts":{s:len(proposal[s]) for s in g.SPLITS},"generator_sha256":g.file_sha(g.__file__),
      "reference_sha256":g.file_sha(g.HERE/"reference_group45.c"),"new_generator_sha256":old.sha(__file__),
      "raw_baseline":g.cross(base),"grouped":cross,"reference":reference,
      "exposure_audit":audits,"candidate_chain_status":chain,
      "protocol":{"fresh_adapter_required":True,"test_once_after_configuration_frozen":True,"no_execution_yet":True},
      "limits":"Known catalogue, prior pack, documented ancestry, practice only; base pretraining unknown."}
    pack=out/"pack";manifest=g.write_pack(pack,proposal,manifest)
    p=dict(previous,experiment="group45-resumable-new-curriculum",manifest_sha256=old.sha(pack/"manifest.json"))
    p["recovery"]={"chunk_steps":14,"retain":2,"checkpoint_every_update":True,
      "identity":micro.fingerprint(root,rt),"runner_sha256":old.sha(HERE/"resumable45.py"),
      "generator_sha256":old.sha(__file__),"test_once":True}
    micro.atomic_json(out/"protocol.json",p)
    print(json.dumps({"protocol_sha256":old.sha(out/"protocol.json"),"counts":manifest["counts"],
       "reference":reference,"raw_baseline":manifest["raw_baseline"],"grouped":cross,"exposure_audit":audits}))
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("root",type=Path);a.add_argument("out",type=Path);p=a.parse_args();prepare(p.root,p.out)
