"""Experimental, local-only freeze of novel/regression M68K v44 holdouts.

Call prepare inside the existing coordinator's approved lease and resource
gates. The selected rows, seeds and all underlying datasets must stay local.
No model promotion, training or production change.
"""
import hashlib
from pathlib import Path
from lineage import sha
from multigeneration import verify_chain, verified_exclusions, read_pinned_report
from freeze_selection import choose_holdout
from commutative_carry_overlap import canonical
from audit_inherited import read, digest, save, rows_of


def lineage_for_evaluate(runs, child, expected, revision, previous):
    line = verify_chain(runs, child, expected, revision, previous)
    line["parent"] = line["chain"][1]["run"]
    line["child"] = child
    return line


def prompt_rows(obj):
    """Only explicit prompt fields in authorized evaluation artifacts."""
    if isinstance(obj, dict):
        if isinstance(obj.get("prompt"), str):
            yield {"prompt": obj["prompt"]}
        for v in obj.values():
            if isinstance(v, (dict,list)):
                yield from prompt_rows(v)
    elif isinstance(obj, list):
        for v in obj:
            if isinstance(v, (dict,list)):
                yield from prompt_rows(v)


def prepare(root, here, child, expected, seed, prior_seeds, prior_inherited,
            other_evals=(), move_pairs=()):
    from independent_eval44 import REV,verified_batch,cur,make_holdout,operand_key,reference,sample
    from verify_trace44 import question
    lab=root/"oracle-fusion/evolution-lab"
    runs=root/"olie-specialist-c68k-arm64-v1/runs"
    previous=read(root/"oracle-fusion/fusion20-eval44/result.json")
    line=lineage_for_evaluate(runs,child,expected,REV,previous)
    actual,keys=verified_exclusions(runs,line,lambda r:verified_batch(r,cur.batch),operand_key)
    root_item=line["chain"][-1]
    p=read_pinned_report(runs/root_item["run"]/"report.json",root_item["report_sha256"])
    c=read_pinned_report(runs/child/"report.json",expected)
    pb=verified_batch(p,cur.batch)
    old,old_cases=sample(p)
    if digest(old)!=previous["holdout_sha256"]:
        raise ValueError("prior holdout hash mismatch")
    old_a,_=make_holdout(rows_of(pb))
    old_b,_=make_holdout(rows_of(pb)+old_a,seed=prior_seeds[0])
    old_c,_=make_holdout(rows_of(pb)+old_a+old_b,seed=prior_seeds[1])
    earlier=old_a+old_b+old_c
    prior_inherited=Path(prior_inherited)
    prior=read(prior_inherited)
    if (prior.get("admitted") is not False or prior.get("scope")!="evaluation_only"
            or digest(prior["novel"])!=prior["novel_sha256"]
            or digest(prior["regression"])!=prior["regression_sha256"]
            or prior["previous_holdout_sha256"]!=previous["holdout_sha256"]):
        raise ValueError("prior inherited holdout mismatch")
    earlier+=prior["novel"]+prior["regression"]
    manifest=[dict(name=prior_inherited.parent.name+"/"+prior_inherited.name,
                   sha256=sha(prior_inherited),rows=len(prior["novel"])+len(prior["regression"]))]
    for file in other_evals:
        file=Path(file);q=list(prompt_rows(read(file)));earlier+=q
        manifest.append(dict(name=file.parent.name+"/"+file.name,sha256=sha(file),rows=len(q)))
    # Optional known MOVE.B tuple pools (x,y,shift): exclude full-register
    # MOVE.B projection conservatively, regardless of requested sub-step.
    extra=set()
    for file in move_pairs:
        file=Path(file);rows=read(file)["rows"]
        for row in rows:
            if (not isinstance(row,list) or len(row)!=3
                    or any(type(v) is not int for v in row)
                    or not 0<=row[0]<2**32 or not 0<=row[1]<2**32):
                raise ValueError("invalid MOVE.B operand pool")
            x,y,_=row;extra.add(("m68k","move.b-full",x&0xffffff00,y&255))
        manifest.append(dict(name=file.parent.name+"/"+file.name,sha256=sha(file),rows=len(rows)))
    practice=[];practice_manifest=[]
    for domain in ("m68k","arm64"):
        file=lab/(domain+"-practice.json");pack=read(file)
        if pack.get("practice_only") is not True:raise ValueError("practice scope")
        practice.extend(pack["rows"])
        practice_manifest.append(dict(domain=domain,sha256=sha(file),rows=len(pack["rows"])))
    # Keep one projection per generated prompt for the duration of this
    # freeze only. A cache miss must still go through the reviewed parser.
    generated = {}
    def project(row):
        prompt = row["prompt"]
        if prompt in generated:
            return generated[prompt]
        return operand_key(row)

    for shard in range(300):
        _,batch=cur.batch(c["curriculum_generation"],shard,"m68k")
        for r in rows_of(batch):
            generated[r["prompt"]] = project(r)
    generated_keys = {canonical(k) for k in generated.values()}
    if None in generated_keys:raise ValueError("unrecognized generated v44 bank")
    bank_exact=set(generated);bankfiles=[]
    import json
    for file in sorted((runs.parent/"curriculum42").glob("bank-*.jsonl")):
        raw=file.read_bytes()
        bankfiles.append(dict(name=file.name,sha256=hashlib.sha256(raw).hexdigest()))
        for rawline in raw.splitlines():
            r=json.loads(rawline)
            if r.get("domain")=="m68k":bank_exact.add(r["prompt"])
    frozen=choose_holdout(question,project,actual,practice,earlier,bank_exact,
                         old,old_cases,seed,extra)
    combined=frozen["novel"]+frozen["regression"]
    cases=frozen["novel_cases"]+frozen["regression_cases"]
    if [r["answer"] for r in combined]!=reference(cases):
        raise ValueError("C reference mismatch")
    frozen.update(scope="evaluation_only",admitted=False,lineage=line,
        novel_sha256=digest(frozen["novel"]),regression_sha256=digest(frozen["regression"]),
        previous_holdout_sha256=digest(old),prior_eval_manifest=manifest,
        practice_manifest=practice_manifest,full_v44_exact_rows=len(generated),
        full_v44_novel_projected_hits=sum(canonical(project(r)) in generated_keys for r in frozen["novel"]),
        full_v44_novel_exact_hits=sum(r["prompt"] in generated for r in frozen["novel"]),
        v42_banks=bankfiles,c_reference=len(combined),training=False,promoted=False)
    save(here/"evaluation-only.json",frozen)
    return {k:v for k,v in frozen.items() if k not in
            ("novel","regression","novel_cases","regression_cases")}
