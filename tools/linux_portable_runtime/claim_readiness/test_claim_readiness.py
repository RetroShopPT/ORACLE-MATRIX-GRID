"""Reproducible, in-memory authenticated M2 protocol witness.

No network, user credentials, real queue, model, or external code execution.
Pass a reviewed matrix_grid_m2.py (or its exact pure protocol section).
"""
import argparse
import hashlib
import importlib.util
import json
import statistics
import time
from pathlib import Path

NODE = "linux-01"
OTHER = "windows-01"
KEYS = {NODE: b"x" * 32, OTHER: b"y" * 32}
NOW = 1798236000
CASES = (
    ("absent", False), ("unready", False), ("stale_61s", False),
    ("future_1s", False), ("other_node_only", False),
    ("invalid_ready_flag", False),
    ("fresh", True), ("fresh_60s", True), ("became_ready", True),
)


def load(path):
    spec = importlib.util.spec_from_file_location("m2_under_test", path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def call(m, db, action, payload, now=NOW, node=NODE):
    return m.process(db, m.packet(KEYS[node], node, action, payload, now), KEYS, now)


def heartbeat(m, db, ready, now=NOW, node=NODE):
    assert call(m, db, "heartbeat", {"ready": ready}, now, node) == {"heartbeat": "accepted"}


def state(db, jid):
    return db.execute("SELECT state,deadline,result FROM jobs WHERE id=?", (jid,)).fetchone()


def one(m, name):
    db = m.connect(":memory:")
    try:
        # Initially queued through the operator's fixed-kind API.
        jid = m.enqueue(db, NODE, "arm64_block47_probe", NOW - 120)
        if name == "unready":
            heartbeat(m, db, True, NOW-2)
            heartbeat(m, db, False, NOW-1)
        elif name == "stale_61s":
            heartbeat(m, db, True, NOW-61)
        elif name == "future_1s":
            # Simulate persisted state after a clock anomaly, not an accepted
            # protocol heartbeat from a future timestamp.
            db.execute("INSERT INTO heartbeats VALUES (?,?,?)", (NODE,NOW+1,1))
            db.commit()
        elif name == "other_node_only":
            heartbeat(m, db, True, NOW-1, OTHER)
        elif name == "invalid_ready_flag":
            # Corrupt persisted readiness flag; normal protocol only saves 0/1.
            db.execute("INSERT INTO heartbeats VALUES (?,?,?)", (NODE,NOW,2))
            db.commit()
        elif name == "fresh":
            heartbeat(m, db, True)
        elif name == "fresh_60s":
            heartbeat(m, db, True, NOW-60)
        elif name == "became_ready":
            heartbeat(m, db, False, NOW-1)
            heartbeat(m, db, True)
        answer = call(m, db, "claim", {})
        job = answer["job"]
        leased = job is not None
        if leased:
            assert job["id"] == jid and job["kind"] == "arm64_block47_probe"
            assert state(db,jid) == ("leased", NOW + m.LEASE, None)
        else:
            assert state(db,jid) == ("queued", None, None)
            # Refusal must not lose the work: a genuine fresh readiness
            # heartbeat allows exactly that same queued job to resume.
            heartbeat(m, db, True, NOW+1)
            job = call(m, db, "claim", {}, NOW+1)["job"]
            assert job["id"] == jid
        return leased
    finally:
        db.close()


def reject(m, fn):
    try:
        fn()
    except m.Rejected:
        return
    raise AssertionError("request should be rejected")


def regressions(m):
    db = m.connect(":memory:")
    try:
        jid = m.enqueue(db,NODE,"hash_probe",NOW-1)
        heartbeat(m,db,True)
        request=m.packet(KEYS[NODE],NODE,"claim",{},NOW)
        first=m.process(db,request,KEYS,NOW)["job"]
        assert first["id"] == jid
        reject(m,lambda:m.process(db,request,KEYS,NOW))
        assert call(m,db,"claim",{}) == {"job":None}
        heartbeat(m,db,False,NOW+1)
        bad={"status":"ok","digest":"0"*64,"elapsed_ms":1}
        good={"status":"ok","digest":m.expected("hash_probe"),"elapsed_ms":1}
        reject(m,lambda:call(m,db,"finish",{"id":jid,"result":bad},NOW+1))
        reject(m,lambda:call(m,db,"finish",{"id":jid,"result":good},NOW+1,OTHER))
        # Readiness is an admission guard, not a way to discard a valid
        # result or revoke a lease which was granted previously.
        done={"accepted":True,"state":"digest_verified"}
        assert call(m,db,"finish",{"id":jid,"result":good},NOW+1)==done
        assert call(m,db,"finish",{"id":jid,"result":good},NOW+2)==done
        assert state(db,jid)[0]=="digest_verified"
        reject(m,lambda:call(m,db,"heartbeat",{"ready":True},NOW-1))
        heartbeat(m,db,True,NOW+3)
        new=m.enqueue_auto(db,"1"*32,"hash_probe",{NODE},NOW+3)
        assert new["status"]=="queued"
        assert m.enqueue_auto(db,"1"*32,"hash_probe",{NODE},NOW+3)["status"]=="existing"
        active=call(m,db,"claim",{},NOW+3)["job"]
        assert active["id"]==new["job_id"]
        late=active["deadline"]+1
        heartbeat(m,db,True,late) # quarantines expired lease
        reject(m,lambda:call(m,db,"finish",{"id":active["id"],"result":good},late))
        retry=m.retry_expired(db,active["id"],late)
        assert retry!=active["id"]
        assert call(m,db,"claim",{},late)["job"]["id"]==retry
        reject(m,lambda:call(m,db,"finish",{"id":active["id"],"result":good},late))
        assert call(m,db,"finish",{"id":retry,"result":good},late)==done
        reject(m,lambda:m.retry_expired(db,active["id"],late))
    finally:
        db.close()


def measure(m, repeats):
    times=[]
    summary={}
    for _ in range(3):
        counts={name:0 for name,_ in CASES}
        t=time.perf_counter()
        for i in range(repeats):
            for name,_ in CASES:
                counts[name]+=int(one(m,name))
        times.append(time.perf_counter()-t)
        if summary: assert counts==summary
        summary=counts
    return {"cases_per_run":len(CASES)*repeats,"runs":3,
            "repeats":repeats,"claims":summary,
            "false_leases":sum(summary[n] for n,allowed in CASES if not allowed),
            "valid_leases":sum(summary[n] for n,allowed in CASES if allowed),
            "false_deferrals":sum(repeats-summary[n] for n,allowed in CASES if allowed),
            "seconds":times,"median_seconds":statistics.median(times),
            "regression_sequence":"pass"}


def main():
    p=argparse.ArgumentParser()
    p.add_argument("source",type=Path)
    p.add_argument("--repeats",type=int,default=80)
    p.add_argument("--require-safe",action="store_true")
    args=p.parse_args()
    if not 1<=args.repeats<=100: p.error("bounded repeats: 1..100")
    m=load(args.source)
    regressions(m)
    report=measure(m,args.repeats)
    report["source_sha256"]=hashlib.sha256(args.source.read_bytes()).hexdigest()
    print(json.dumps(report,sort_keys=True))
    if args.require_safe:
        assert report["false_leases"]==report["false_deferrals"]==0


if __name__=="__main__":
    main()
