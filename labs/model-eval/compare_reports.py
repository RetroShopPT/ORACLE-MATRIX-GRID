"""Pair local exact-answer evaluation reports without revealing prompts or seed."""
import argparse
import json
import math
import re
from urllib.parse import urlparse
from pathlib import Path

KEYS=("suite_sha256","node","backend","threads","context","device")
def index(report):
    rows=report["rows"]
    ids=[x["id"] for x in rows]
    if not rows or len(set(ids))!=len(ids) or type(report.get("total")) is not int or report["total"]!=len(rows):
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

def _compare(before,after,*,verified,timing=True):
    a,b=index(before),index(after)
    if a.keys()!=b.keys() or any(a[i]["domain"]!=b[i]["domain"] for i in a):
        raise ValueError("case/domain mismatch")
    gains=sum(not a[i]["correct"] and b[i]["correct"] for i in a)
    regressions=sum(a[i]["correct"] and not b[i]["correct"] for i in a)
    return dict(comparison_verified=verified,timing_comparable=timing,suite_sha256=before["suite_sha256"],cases=len(a),baseline_correct=before["correct"],candidate_correct=after["correct"],baseline_complete=before["complete"],candidate_complete=after["complete"],gains=gains,regressions=regressions,
                accuracy_change_pp=round(100*(gains-regressions)/len(a),2),
                paired_total=latency(a,b,"total_ms") if timing else latency({},{},"total_ms"),
                paired_ttft=latency(a,b,"ttft_ms") if timing else latency({},{},"ttft_ms"))


IDENTITY_KEYS=("node","engine_revision","model_revision","device","execution_config")
SETTINGS_KEYS=("backend","route","seed","temperature","max_tokens","context")
SHA256=re.compile(r"[0-9a-f]{64}")
SCOPE="synthetic exact-answer model-only loopback; not Morpheus E2E; no learning claim"

def contract(report):
    """Validate metadata from a guarded, pinned probe; not a model attestation."""
    ident=report.get("comparison_identity")
    settings=report.get("comparison_settings")
    if type(ident) is not dict or set(ident)!=set(IDENTITY_KEYS) or any(
        type(ident[k]) is not str or not ident[k].strip() for k in IDENTITY_KEYS):
        raise ValueError("missing or malformed pinned identity")
    if not SHA256.fullmatch(ident["model_revision"]):
        raise ValueError("model digest not pinned")
    if type(settings) is not dict or set(settings)!=set(SETTINGS_KEYS):
        raise ValueError("missing or malformed run settings")
    if (type(settings["seed"]) is not int or
        type(settings["temperature"]) is not int or settings["temperature"]!=0 or
        type(settings["max_tokens"]) is not int or settings["max_tokens"]!=96 or
        type(settings["context"]) is not int or settings["context"]!=1024 or
        settings["backend"] not in ("llama","ollama") or type(settings["route"]) is not str):
        raise ValueError("unexpected frozen probe settings")
    route=urlparse(settings["route"])
    expected="/v1/chat/completions" if settings["backend"]=="llama" else "/api/chat"
    if (route.scheme!="http" or route.hostname not in ("127.0.0.1","::1","localhost") or
        route.username is not None or route.password is not None or
        route.path!=expected or route.query or route.fragment):
        raise ValueError("unexpected probe route")
    if (report.get("backend")!=settings["backend"] or report.get("seed")!=settings["seed"] or
        report.get("scope")!=SCOPE or type(report.get("suite_sha256")) is not str or
        not SHA256.fullmatch(report["suite_sha256"]) or
        type(report.get("model")) is not str or not report["model"].strip()):
        raise ValueError("inconsistent or missing report scope")
    # Optional legacy metadata must not contradict the pinned source of truth.
    for k in ("node","device","engine_revision","model_revision","execution_config"):
        if k in report and report[k]!=ident[k]:
            raise ValueError("contradictory identity: "+k)
    for k in ("context","temperature","max_tokens"):
        if k in report and (type(report[k]) is not type(settings[k]) or report[k]!=settings[k]):
            raise ValueError("contradictory setting: "+k)
    sessions=report.get("sessions")
    timing=report.get("timing_comparable")
    if (type(report.get("total")) is not int or type(sessions) is not int or
        not 1<=sessions<=report["total"] or type(timing) is not bool or timing!=(sessions==1)):
        raise ValueError("inconsistent session metadata")
    return ident,settings,timing

def compare(before,after):
    """Compare only complete reports with matching pinned route/configuration.

    Model identity may differ (that's the experiment); caller-declared
    execution configuration must match. Multi-session accuracy is usable but
    latency is explicitly unavailable, even if stale row metrics are present.
    """
    a,sa,ta=contract(before); b,sb,tb=contract(after)
    if before["suite_sha256"]!=after["suite_sha256"]:
        raise ValueError("unmatched suite")
    for k in IDENTITY_KEYS:
        if k!="model_revision" and a[k]!=b[k]:
            raise ValueError("unmatched identity: "+k)
    for k in SETTINGS_KEYS:
        if type(sa[k]) is not type(sb[k]) or sa[k]!=sb[k]:
            raise ValueError("unmatched setting: "+k)
    return _compare(before,after,verified=True,timing=ta and tb)

def compare_legacy(before,after):
    """Explicit historical analysis only; never qualifies for model ranking."""
    for k in KEYS:
        if k not in before or k not in after or before[k]!=after[k]:
            raise ValueError("unmatched legacy scope: "+k)
    return _compare(before,after,verified=False,timing=False)

def selftest():
    from copy import deepcopy
    rows=[dict(id="a",domain="m68k",correct=True,completed=True,total_ms=2,ttft_ms=1),dict(id="b",domain="arm64",correct=False,completed=True,total_ms=8,ttft_ms=3)]
    before={**dict(zip(KEYS,["hash","linux","llama",2,1024,"CPU"])), "rows":rows,"total":2,"correct":1,"complete":2}
    after=deepcopy(before);after["rows"][0].update(correct=False,completed=False)
    after["rows"][1].update(correct=True,total_ms=4,ttft_ms=2);after["complete"]=1
    r=compare_legacy(before,after)
    assert r["gains"]==1 and r["regressions"]==1 and r["accuracy_change_pp"]==0
    assert r["comparison_verified"] is False and r["paired_total"]["pairs"]==0
    for mutate in (lambda j:j.update(suite_sha256="other"),lambda j:j.update(node="other"),lambda j:j["rows"][1].update(id="a"),lambda j:j["rows"][1].update(domain="other"),lambda j:j.update(correct=2),lambda j:j["rows"][0].update(correct=True)):
        bad=deepcopy(after);mutate(bad)
        try:compare_legacy(before,bad)
        except ValueError:pass
        else:raise AssertionError("invalid report accepted")
    print("8 comparator regression groups passed")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("baseline",nargs="?");p.add_argument("candidate",nargs="?");p.add_argument("--selftest",action="store_true");p.add_argument("--legacy-unverified",action="store_true");a=p.parse_args()
    if a.selftest:selftest()
    else:
        if not a.baseline or not a.candidate:p.error("two reports required")
        fn=compare_legacy if a.legacy_unverified else compare
        print(json.dumps(fn(json.loads(Path(a.baseline).read_text()),json.loads(Path(a.candidate).read_text())),sort_keys=True))
