"""Private, bounded comparable synthetic provider observations; no prompt/output."""
import json, datetime as dt, math, fcntl, re
from collections import Counter
from orchestrator import ROOT, atomic, MIN_FREE_GIB
from scheduler import disk_floor_ok
from training_engine import safe_read
STATE=ROOT/"state";MAX_ROWS=128
def record(result,state=STATE):
    if not result.get("network") or result.get("status") not in ("validated_synthetic_answer","unexpected_answer"):return False
    if not disk_floor_ok(ROOT,MIN_FREE_GIB+0.02):return False
    provider=result.get("provider","");model=result.get("model","");elapsed=result.get("elapsed_ms")
    if provider not in ("openai","claude","gemini","gemini-interactions","wolfram") or not re.fullmatch(r"[a-zA-Z0-9._-]{1,100}",model) or type(elapsed) not in (int,float) or not math.isfinite(elapsed) or not 0<=elapsed<=60000:return False
    path=state/"model-benchmarks.json"
    with (state/"worker.lock").open("a") as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return False
        rows=safe_read(path) or []
        if not isinstance(rows,list):raise ValueError("Invalid benchmark ledger")
        rows.append({"provider":provider,"model":model,"benchmark":"public_arithmetic_17_plus_25_v1","status":result["status"],"elapsed_ms":elapsed,"observed_at":dt.datetime.now(dt.timezone.utc).isoformat()})
        atomic(path,json.dumps(rows[-MAX_ROWS:],indent=2)+"\n")
        return True
def summary(state=STATE):
    rows=safe_read(state/"model-benchmarks.json") or []
    counts=Counter((r["provider"],r["model"],r["benchmark"],r["status"]) for r in rows)
    out=[{"provider":p,"model":m,"benchmark":b,"status":s,"samples":n} for (p,m,b,s),n in sorted(counts.items())]
    return {"observations":out,"total":len(rows),"note":"Only explicit live synthetic responses are stored. No general quality ranking, automatic model calls, raw output, credentials or private content."}
