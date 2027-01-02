#!/usr/bin/env python3
"""Oracle workflow bridge: a bounded, local review queue and safe creative handoff."""
import argparse
from contextlib import closing
import datetime as dt
import json
from pathlib import Path
import re
import shutil
import sqlite3
import sys
import coordinator as coord
import oracle_multi_ai as multi

VERSION="1.4.0-alpha.5"
HERE=Path(__file__).resolve().parent
QUEUE=HERE/"workflow-queue.sqlite3"
SAFE_KINDS=("grid_status","provider_readiness")
REVIEW_KINDS=("llapi_candidate_plan","synthetic_probe_plan")
KINDS=SAFE_KINDS+REVIEW_KINDS
VALID_ID=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z")
MAX_JOBS=128
MAX_PENDING=16
MAX_PER_TICK=3

def utc():
    return dt.datetime.now(dt.timezone.utc).isoformat()

def db_open(path):
    if shutil.disk_usage(path.parent).free<coord.FLOOR: raise ValueError("disk_floor")
    conn=sqlite3.connect(path,timeout=2)
    conn.execute("CREATE TABLE IF NOT EXISTS jobs (request_id TEXT PRIMARY KEY, kind TEXT NOT NULL, state TEXT NOT NULL, created TEXT NOT NULL, completed TEXT, result TEXT)")
    return conn

def get_row(conn,request_id):
    r=conn.execute("SELECT request_id,kind,state,created,completed,result FROM jobs WHERE request_id=?",(request_id,)).fetchone()
    if not r: return None
    return dict(zip(("request_id","kind","state","created","completed","result"),r)) | {"result":json.loads(r[5]) if r[5] else None}

def submit(request_id,kind,path=QUEUE):
    if not isinstance(request_id,str) or not VALID_ID.fullmatch(request_id): raise ValueError("invalid_request_id")
    if kind not in KINDS: raise ValueError("invalid_kind")
    state="queued" if kind in SAFE_KINDS else "review_required"
    with closing(db_open(path)) as conn:
        with conn:
            conn.execute("BEGIN IMMEDIATE")
            existing=get_row(conn,request_id)
            if existing:
                if existing["kind"]!=kind: raise ValueError("request_id_conflict")
                return existing
            if conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]>=MAX_JOBS:
                raise ValueError("queue_capacity_review_required")
            if conn.execute("SELECT COUNT(*) FROM jobs WHERE state IN ('queued','review_required')").fetchone()[0]>=MAX_PENDING:
                raise ValueError("pending_capacity")
            conn.execute("INSERT INTO jobs(request_id,kind,state,created) VALUES(?,?,?,?)",(request_id,kind,state,utc()))
        return get_row(conn,request_id)

def get_task(request_id,path=QUEUE):
    if not isinstance(request_id,str) or not VALID_ID.fullmatch(request_id): raise ValueError("invalid_request_id")
    if not path.is_file(): return None
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True,timeout=2)) as conn:
        return get_row(conn,request_id)

def safe_summary(report):
    counts={}
    for item in report.get("queue",{}).get("counts",[]):
        state=item["state"]
        counts[state]=counts.get(state,0)+item["count"]
    return {"version":VERSION,"grid_status":report.get("grid",{}).get("status","unknown"),
            "fresh":bool(report.get("grid",{}).get("fresh")), "queue_counts":counts,
            "local_status":report.get("local_router",{}).get("status","unknown"),
            "local_model_count":report.get("local_router",{}).get("installed_models",0),
            "cloud_configured":{n:bool(p.get("key_present") and p.get("model_configured")) for n,p in report.get("cloud",{}).items()},
            "onnx_search_qualified":report.get("onnx",{}).get("search_qualified") is True,
            "onnx_intent_qualified":report.get("onnx",{}).get("intent_qualified") is True,
            "muse_downloaded":report.get("muse_glimmer",{}).get("downloaded") is True,
            "muse_qualified":report.get("muse_glimmer",{}).get("qualified") is True,
            "codex_qualified":report.get("codex",{}).get("qualification")=="qualified" and report.get("codex",{}).get("auth_verified") is True,
            "claude_installed":report.get("claude_code",{}).get("installed") is True,
            "claude_plan_ready":report.get("claude_code",{}).get("plan_eligible") is True,
            "claude_smoke_passed":report.get("claude_code",{}).get("smoke_passed") is True,
            "cloud_calls":False,"writes_to_existing_grid":False,"learning_promotion":False}

def drain(report,path=QUEUE):
    summary=safe_summary(report)
    with closing(db_open(path)) as conn:
        with conn:
            conn.execute("BEGIN IMMEDIATE")
            pending=conn.execute("SELECT request_id,kind FROM jobs WHERE state='queued' ORDER BY created,request_id LIMIT ?",(MAX_PER_TICK,)).fetchall()
            completed=[]
            for rid,kind in pending:
                if kind not in SAFE_KINDS: continue
                result=summary if kind=="grid_status" else {"cloud_configured":summary["cloud_configured"],"cloud_calls":False}
                conn.execute("UPDATE jobs SET state='completed',completed=?,result=? WHERE request_id=? AND state='queued'",
                    (utc(),json.dumps(result,ensure_ascii=True),rid))
                completed.append(rid)
    return completed

def tick(path=QUEUE,run=coord.tick):
    report=run()
    return {"version":VERSION,"completed_request_ids":drain(report,path),"status":safe_summary(report)}

def plan(kind):
    if kind not in KINDS: raise ValueError("invalid_kind")
    if kind in SAFE_KINDS:
        return {"kind":kind,"approved_scope":"read_only","execution":"local scheduled coordinator tick"}
    if kind=="llapi_candidate_plan":
        steps=["Resolve explicitly authorized repository and exact branch",
               "Fetch upstream and create an isolated candidate worktree",
               "Stop on merge conflict; run reviewed compilation and regression checks",
               "Collect commit SHAs and test evidence; draft PR only after human approval"]
    else:
        steps=["Check current enrolled nodes and existing resource guard",
               "Submit only an already-reviewed fixed synthetic probe via existing M2 allocator",
               "Collect verified receipt; do not bypass queue reservation or review policy"]
    return {"kind":kind,"state":"review_required","steps":steps,"executed":False,"automatic_merge":False}

def creative_brief(media_type,brief,reviewed_public=False,rights_confirmed=False):
    if media_type not in ("image","video","avatar","voiceover"): raise ValueError("invalid_media_type")
    if reviewed_public is not True: raise ValueError("public_review_required")
    if media_type in ("avatar","voiceover") and rights_confirmed is not True:
        raise ValueError("consent_for_likeness_or_voice_required")
    if not isinstance(brief,str) or not brief.strip() or len(brief.encode("utf-8"))>2048 or multi.SECRET.search(brief):
        raise ValueError("invalid_or_sensitive_brief")
    return {"provider":"SHIFT AI","media_type":media_type,"brief":brief,
            "status":"manual_handoff","target":"https://suite.shiftai.club/",
            "api_verified":False,"uploaded":False,"generated":False,"paid":False,
            "review":"Review prompt and asset rights again before manually submitting. Original or authorized media only."}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="action",required=True)
    sub.add_parser("tick"); sub.add_parser("status")
    s=sub.add_parser("submit"); s.add_argument("request_id");s.add_argument("kind",choices=KINDS)
    s=sub.add_parser("get");s.add_argument("request_id")
    s=sub.add_parser("plan");s.add_argument("kind",choices=KINDS)
    args=parser.parse_args()
    try:
        if args.action=="tick": result=tick()
        elif args.action=="status": result=safe_summary(coord.status())
        elif args.action=="submit": result=submit(args.request_id,args.kind)
        elif args.action=="get": result=get_task(args.request_id)
        else: result=plan(args.kind)
        print(json.dumps(result,ensure_ascii=True,indent=2)); return 0
    except (OSError,ValueError,RuntimeError,sqlite3.Error) as exc:
        print("Blocked: "+type(exc).__name__,file=sys.stderr);return 2

if __name__=="__main__": raise SystemExit(main())
