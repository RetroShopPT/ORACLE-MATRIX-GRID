"""Five-minute local evolution coordinator; bounded experiments, no model promotion."""
import hashlib
import json
import os
import sys
import time
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
TECH=ROOT/"olie-technical-v21"
STATE=ROOT/"olie-specialist-c68k-arm64-v1"
sys.path.insert(0,str(TECH))
INTERVAL=300

def read(path):
    return json.loads(path.read_bytes())

def atomic(path,data):
    temp=path.with_suffix(".tmp")
    temp.write_text(json.dumps(data,ensure_ascii=True,sort_keys=True),encoding="utf-8")
    os.replace(temp,path)

def slot(now):
    return int(now//INTERVAL)

def choose(paths,seen):
    """Newest completed M68K candidate with verifiable provenance, one per cycle."""
    for p in paths:
        raw=p.read_bytes()
        r=json.loads(raw)
        if r.get("evaluation_scope")!="v44_m68k" or r.get("accepted_experimental") is not True:
            continue
        key=hashlib.sha256(raw).hexdigest()
        if key not in seen:
            return p,r,key
    return None

def observed_keys(here):
    keys=set()
    for p in here.glob("cycle10-*.json"):
        if not p.stem[8:].isdigit(): continue
        r=read(p)
        if r.get("status")=="audited" and r.get("candidate_hash"):
            keys.add(r["candidate_hash"])
    return keys

def priority(report,metrics):
    if report.get("prior_experimental"):
        return "verify_adapter_lineage_before_independent_evaluation"
    if any(v["projected_hits"] or v["exact_hits"] or
           v["source_recognized"]!=v["source_rows"] or
           v["target_recognized"]!=v["target_rows"] for v in metrics.values()):
        return "review_split_overlap_or_coverage"
    return "evaluate_on_new_independent_holdout_when_worker_available"

def paused():
    return (any((p/"PAUSE").exists() for p in (ROOT,HERE,TECH,STATE,ROOT/"olie53"))
            or (ROOT/"xld"/"oracle_inference_active.json").exists())

def latest_grid():
    paths=sorted((ROOT/"oracle-fusion"/"nats-lab20").glob("cycle-*.json"),reverse=True)
    if not paths:return None
    r=read(paths[0])
    return {k:r.get(k) for k in ("slot","status","jobs","recovered","late_duplicate_rejected","pending")}

def main():
    if paused():return
    from guard import lock
    sys.path.insert(0,str(ROOT/"olie53"))
    import worker
    worker.guard()
    # Existing task uses IgnoreNew; OS lock also prevents a manual duplicate.
    with lock(HERE/"cycle10.lock"):
        now=time.time()
        out=HERE/f"cycle10-{slot(now)}.json"
        if out.exists() or paused():return
        paths=sorted((STATE/"runs").glob("continuous-*/report.json"),reverse=True)[:80]
        r={"slot":slot(now),"interval_seconds":INTERVAL,"observed_at":int(now),"training":False,"promoted":False,
           "practice_archived":False,"grid":latest_grid(),"reports_observed":len(paths)}
        candidate=choose(paths,observed_keys(HERE))
        if candidate:
            from operand_overlap import verified_batch,cross_splits
            import curriculum44
            p,report,key=candidate
            # This is read-only CPU work over 100 synthetic rows; never load a model.
            metrics=cross_splits(verified_batch(report,curriculum44.batch))
            r.update(status="audited",candidate=p.parent.name,candidate_hash=key,
                     baseline="exact_text",comparison="projected_operands",metrics=metrics,
                     next=priority(report,metrics),scores=report["scores"],
                     prior_experimental=report.get("prior_experimental"))
        else:
            # Existing supervisor owns the shared XLD lock, gates and pack writes.
            # It may defer without interrupting training.
            import evolution
            deferral=HERE/"deferred.json"
            before=deferral.stat().st_mtime_ns if deferral.exists() else None
            audit=HERE/f"audit-{int(now//300)}.json"
            evolution.main()
            after=deferral.stat().st_mtime_ns if deferral.exists() else None
            if audit.exists():
                r.update(status="practice_checked",audit=read(audit),next="review_practice_evidence")
            elif after!=before:
                r.update(status="deferred",reason=read(deferral).get("reason"),
                         next="retry_without_interrupting_worker")
            else:
                r.update(status="no_new_evidence",next="retry_next_cycle")
        atomic(out,r)
        print(json.dumps(r,ensure_ascii=True))

if __name__=="__main__":
    main()
