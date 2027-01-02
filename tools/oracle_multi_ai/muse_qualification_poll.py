#!/usr/bin/env python3
"""Periodic, bounded local qualification only; never lowers resource/admission floors."""
import datetime as dt
import json
import os
from pathlib import Path
import tempfile
import muse_glimmer as muse

RECEIPT=muse.DIR/"qualification-poll.json"
def read():
    try:return json.loads(RECEIPT.read_text(encoding="utf-8"))
    except (OSError,ValueError,TypeError):return {}
def now():return dt.datetime.now(dt.timezone.utc)
def save(result):
    fd,tmp=tempfile.mkstemp(prefix=".qualification-",dir=muse.DIR)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as f:
            json.dump(result,f,ensure_ascii=True);f.flush();os.fsync(f.fileno())
        os.replace(tmp,RECEIPT)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
def main():
    previous=read(); t=now()
    report={"utc":t.isoformat(),"status":"deferred","external_api_calls":0,"production_dispatch":False,
            "downloaded":muse.downloaded(),"qualified":muse.qualified(),
            "last_attempt":previous.get("last_attempt"),"last_result":previous.get("last_result")}
    if report["qualified"]:report["status"]="qualified"
    elif not report["downloaded"]:report["reason"]="download_pending"
    elif previous.get("last_result")=="review":report["reason"]="review_required"
    elif not muse.ready():report["reason"]="resource_or_grid_busy"
    else:
        try:age=(t-dt.datetime.fromisoformat(previous["last_attempt"])).total_seconds()
        except (ValueError,TypeError,KeyError):age=21601
        if age<21600:report["reason"]="cooldown"
        else:
            report["last_attempt"]=t.isoformat();report["last_result"]="attempt_started";save(report)
            result=muse.smoke_test()
            report["last_result"]=result.get("status","deferred")
            report["qualified"]=muse.qualified()
            report["status"]="qualified" if report["qualified"] else "deferred"
            report["reason"]=result.get("error","qualification_complete")
    save(report)
    print(json.dumps(report,ensure_ascii=True))
if __name__=="__main__":main()
