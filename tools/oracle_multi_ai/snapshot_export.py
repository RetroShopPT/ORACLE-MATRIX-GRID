#!/usr/bin/env python3
"""Emit a portable aggregate-only snapshot; no machine names, keys, prompts, or paths."""
import datetime as dt
import json
import coordinator as coord
import workflow_bridge as work

STATES=("queued","running","completed","failed","deferred","verified","cancelled","leased","expired","done","digest_verified","review_required")
HEALTH=("operational","healthy","ready","degraded","unavailable","unknown","ok")
def snapshot(report):
    s=work.safe_summary(report)
    return {"schema":"oracle-readonly-snapshot-v1",
        "generated_at":dt.datetime.now(dt.timezone.utc).isoformat(),
        "grid_status":s["grid_status"] if s["grid_status"] in HEALTH else "unknown",
        "fresh":s["fresh"],"queue_counts":{k:v for k,v in s["queue_counts"].items() if k in STATES and type(v) is int and v>=0},
        "local_model_count":max(0,s["local_model_count"]) if type(s["local_model_count"]) is int else 0,
        "onnx_search_qualified":s["onnx_search_qualified"],"onnx_intent_qualified":s["onnx_intent_qualified"],
        "muse_downloaded":s["muse_downloaded"],"muse_qualified":s["muse_qualified"],
        "codex_qualified":s["codex_qualified"],
        "claude_installed":s["claude_installed"],"claude_plan_ready":s["claude_plan_ready"],"claude_smoke_passed":s["claude_smoke_passed"],
        "cloud_calls":0,"production_dispatch":False}
if __name__=="__main__":
    print(json.dumps(snapshot(coord.status()),ensure_ascii=True))
