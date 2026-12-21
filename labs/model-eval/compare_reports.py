"""Pair local exact-answer evaluation reports without revealing prompts or seed."""
import argparse
import json
import math
from pathlib import Path

KEYS=("suite_sha256","node","backend","threads","context","device")
def index(report):
    rows=report["rows"]
    ids=[x["id"] for x in rows]
    if not rows or len(set(ids))!=len(ids) or report["total"]!=len(rows):
        raise ValueError("duplicate or inconsistent case count")
    for x in rows:
        if type(x["correct"]) is not bool or type(x["completed"]) is not bool:
            raise ValueError("invalid score")
        if x["correct"] and not x["completed"]:raise ValueError("incomplete exact score")
    if report["correct"]!=sum(x["correct"] for x in rows) or report["complete"]!=sum(x["completed"] for x in rows):
        raise ValueError("inconsistent aggregate")
    return {x["id"]:x for x in rows}

def quantile(values,p):
    return round(sorted(values)[math.ceil(len(values)*p)-1],3) if values else None
def latency(a,b,key):
    pairs=[]
    for i in a:
        x,y=a[i],b[i]
        # Only samples completed by both; TTFT no visible content is missing.
        if not (x["completed"] and y["completed"]):continue
        u,v=x.get(key),y.get(key)
        if all(isinstance(z,(int,float)) and not isinstance(z,bool) and math.isfinite(z) and z>=0 for z in (u,v)):
            pairs.append((u,v))
    p50a=quantile([x[0] for x in pairs],.5)
    p50b=quantile([x[1] for x in pairs],.5)
    return dict(pairs=len(pairs),baseline_p50_ms=p50a,candidate_p50_ms=p50b,
                baseline_p95_ms=quantile([x[0] for x in pairs],.95),
                candidate_p95_ms=quantile([x[1] for x in pairs],.95),
                p50_change_pct=round(100*(p50b/p50a-1),2) if p50a and p50b is not None else None)

def compare(before,after):
    for k in KEYS:
        if k not in before or k not in after or before[k]!=after[k]:
            raise ValueError("unmatched scope: "+k)
    a,b=index(before),index(after)
    if a.keys()!=b.keys() or any(a[i]["domain"]!=b[i]["domain"] for i in a):
        raise ValueError("case/domain mismatch")
    gains=sum(not a[i]["correct"] and b[i]["correct"] for i in a)
    regressions=sum(a[i]["correct"] and not b[i]["correct"] for i in a)
    return dict(suite_sha256=before["suite_sha256"],cases=len(a),baseline_correct=before["correct"],candidate_correct=after["correct"],baseline_complete=before["complete"],candidate_complete=after["complete"],gains=gains,regressions=regressions,
                accuracy_change_pp=round(100*(gains-regressions)/len(a),2),
                paired_total=latency(a,b,"total_ms"),paired_ttft=latency(a,b,"ttft_ms"))

def selftest():
    from copy import deepcopy
    rows=[dict(id="a",domain="m68k",correct=True,completed=True,total_ms=2,ttft_ms=1),dict(id="b",domain="arm64",correct=False,completed=True,total_ms=8,ttft_ms=3)]
    before={**dict(zip(KEYS,["hash","linux","llama",2,1024,"CPU"])), "rows":rows,"total":2,"correct":1,"complete":2}
    after=deepcopy(before);after["rows"][0].update(correct=False,completed=False)
    after["rows"][1].update(correct=True,total_ms=4,ttft_ms=2);after["complete"]=1
    r=compare(before,after)
    assert r["gains"]==1 and r["regressions"]==1 and r["accuracy_change_pp"]==0
    assert r["paired_total"]["pairs"]==1 and r["paired_total"]["p50_change_pct"]==-50
    for mutate in (lambda j:j.update(suite_sha256="other"),lambda j:j.update(node="other"),lambda j:j["rows"][1].update(id="a"),lambda j:j["rows"][1].update(domain="other"),lambda j:j.update(correct=2),lambda j:j["rows"][0].update(correct=True)):
        bad=deepcopy(after);mutate(bad)
        try:compare(before,bad)
        except ValueError:pass
        else:raise AssertionError("invalid report accepted")
    print("8 comparator regression groups passed")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("baseline",nargs="?");p.add_argument("candidate",nargs="?");p.add_argument("--selftest",action="store_true");a=p.parse_args()
    if a.selftest:selftest()
    else:
        if not a.baseline or not a.candidate:p.error("two reports required")
        print(json.dumps(compare(json.loads(Path(a.baseline).read_text()),json.loads(Path(a.candidate).read_text())),sort_keys=True))
