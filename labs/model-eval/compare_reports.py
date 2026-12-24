"""Pair local exact-answer evaluation reports without revealing prompts or seed."""
import argparse
import json
import math
import re
from urllib.parse import urlparse
from pathlib import Path
from collections import Counter
import ollama_residency as gpu
from probe_checkpoint import validate as validate_checkpoint_row

from model_probe import cases, fingerprint

def _unique_report_object(pairs):
    """Reject duplicate decoded names before scope or score validation."""
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("ambiguous report JSON field")
    return obj


def _invalid_report_constant(_):
    raise ValueError("non-JSON report constant")


def load_report(path):
    """Decode a UTF-8 report without silently discarding conflicting evidence."""
    return json.loads(Path(path).read_text(encoding="utf-8"),
                      object_pairs_hook=_unique_report_object,
                      parse_constant=_invalid_report_constant)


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

# Historical "complete" means terminal stop, not necessarily a visible answer.
# Keep the original metric and protocol unchanged; audit visible completion
# using only already-redacted diagnostics, never thinking or answer text.
def visible_status(row):
    diagnostic = row.get("diagnostic")
    if not row["completed"]:
        return "non_stop"
    if row["correct"]:
        return "visible_stop" if diagnostic == "exact" else "unknown"
    if diagnostic == "empty":
        return "empty_stop"
    if diagnostic in ("format_numeric_match", "wrong_integer",
                      "format_possible_match", "non_exact_or_ambiguous"):
        return "visible_stop"
    return "unknown"


def visible_coverage(a, b, timing):
    keys = ("visible_stop", "empty_stop", "non_stop", "unknown")
    def counts(rows):
        totals = dict.fromkeys(keys, 0)
        by_domain = {}
        for row in rows.values():
            status = visible_status(row)
            totals[status] += 1
            by_domain.setdefault(row["domain"], dict.fromkeys(keys, 0))[status] += 1
        return dict(totals, by_domain=dict(sorted(by_domain.items())))
    before, after = counts(a), counts(b)
    # Unknown historical diagnostics must not be interpreted as either
    # delivered or missing answers; suppress a misleading full-set delta.
    delta = (after["visible_stop"] - before["visible_stop"]
             if not (before["unknown"] or after["unknown"]) else None)
    pairs = [i for i in a if timing and visible_status(a[i]) == "visible_stop"
             and visible_status(b[i]) == "visible_stop"]
    left, right = ({i: a[i] for i in pairs}, {i: b[i] for i in pairs})
    return dict(baseline=before, candidate=after, visible_stop_delta=delta,
                paired_visible_total=latency(left,right,"total_ms"),
                paired_visible_ttft=latency(left,right,"ttft_ms"))


def _compare(before,after,*,verified,timing=True):
    a,b=index(before),index(after)
    if a.keys()!=b.keys() or any(a[i]["domain"]!=b[i]["domain"] for i in a):
        raise ValueError("case/domain mismatch")
    gains=sum(not a[i]["correct"] and b[i]["correct"] for i in a)
    regressions=sum(a[i]["correct"] and not b[i]["correct"] for i in a)
    return dict(comparison_verified=verified,timing_comparable=timing,suite_sha256=before["suite_sha256"],cases=len(a),baseline_correct=before["correct"],candidate_correct=after["correct"],baseline_complete=before["complete"],candidate_complete=after["complete"],gains=gains,regressions=regressions,
                accuracy_change_pp=round(100*(gains-regressions)/len(a),2),
                paired_total=latency(a,b,"total_ms") if timing else latency({},{},"total_ms"),
                paired_ttft=latency(a,b,"ttft_ms") if timing else latency({},{},"ttft_ms"),
                final_answer_coverage=visible_coverage(a,b,timing))


IDENTITY_KEYS=("node","engine_revision","model_revision","device","execution_config")
SETTINGS_KEYS=("backend","route","seed","temperature","max_tokens","context")
RESIDENCY_KEYS=("keep_alive_s","residency_contract")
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
    if type(settings) is not dict or set(settings) not in (
            set(SETTINGS_KEYS),set(SETTINGS_KEYS+RESIDENCY_KEYS)):
        raise ValueError("missing or malformed run settings")
    explicit="keep_alive_s" in settings
    if explicit and (settings.get("backend")!="ollama" or
            type(settings["keep_alive_s"]) is not int or not 1<=settings["keep_alive_s"]<=60 or
            settings["residency_contract"] not in ("cold_then_resident",gpu.CONTRACT)):
        raise ValueError("invalid bounded residency contract")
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
    observations=[x.get("resident_before") for x in report.get("rows",[])]
    if explicit:
        if (type(report.get("seed")) is not int or
            [x["id"] for x in report.get("rows",[])]!=[x["id"] for x in cases(report["seed"])] or
            not observations or observations[0]!="cold" or
            any(x not in ("cold","resident") for x in observations) or
            observations.count("cold")!=sessions):
            raise ValueError("invalid observed residency coverage")
        if settings["residency_contract"] == gpu.CONTRACT:
            for row in report["rows"]:
                if row.get("resident_after") != "resident":
                    raise ValueError("post-response residency missing")
                # Reuse the same admitted-row contract as checkpoint resume.
                # Independent frozen ID/domain coverage is checked below.
                validate_checkpoint_row(row, row, gpu.CONTRACT, timing=timing)
    elif any(x is not None for x in observations):
        raise ValueError("unbound residency observation")
    if not explicit or settings["residency_contract"] != gpu.CONTRACT:
        if any(k in row for row in report["rows"] for k in ("resident_after", *gpu.METRICS)):
            raise ValueError("unbound GPU residency evidence")
    return ident,settings,timing


def _frozen_manifest(seed, expected_suite_sha256):
    """Regenerate and independently pin one suite for this comparison only."""
    if (type(expected_suite_sha256) is not str or
            not SHA256.fullmatch(expected_suite_sha256)):
        raise ValueError("independent suite pin required")
    if type(seed) is not int:
        raise ValueError("missing or invalid suite seed")
    expected = cases(seed)
    if fingerprint(expected) != expected_suite_sha256:
        raise ValueError("report suite differs from independently pinned suite")
    return {row["id"]: row["domain"] for row in expected}


def _validate_against_manifest(report, seed, expected_suite_sha256, by_id):
    # Both reports are checked against the pinned seed, hash and domain map,
    # even when one suite regeneration is shared. No cross-call cache.
    if type(report.get("seed")) is not int or report["seed"] != seed:
        raise ValueError("missing or invalid suite seed")
    if report.get("suite_sha256") != expected_suite_sha256:
        raise ValueError("report suite differs from independently pinned suite")
    actual=index(report)
    if actual.keys()!=by_id.keys() or any(
        actual[i]["domain"]!=domain for i,domain in by_id.items()):
        raise ValueError("incomplete or substituted frozen case coverage")
    return dict(cases=len(by_id),by_domain=dict(sorted(Counter(by_id.values()).items())))


def validate_coverage(report, expected_suite_sha256):
    """Check all generated IDs/domains against an independently supplied pin.

    Does not validate the engine, attest model responses, or qualify legacy
    scores for ranking. Prompts/answers/seed stay local; return counts only.
    An incomplete *response* is still a case; a missing case is not.
    """
    seed=report.get("seed")
    return _validate_against_manifest(report, seed, expected_suite_sha256,
                                     _frozen_manifest(seed, expected_suite_sha256))


def compare(before,after,*,expected_suite_sha256=None):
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
    if set(sa)!=set(sb):
        raise ValueError("unmatched residency protocol")
    for k in sa:
        if type(sa[k]) is not type(sb[k]) or sa[k]!=sb[k]:
            raise ValueError("unmatched setting: "+k)
    seed=before.get("seed")
    manifest=_frozen_manifest(seed,expected_suite_sha256)
    coverage=_validate_against_manifest(before,seed,expected_suite_sha256,manifest)
    _validate_against_manifest(after,seed,expected_suite_sha256,manifest)
    return dict(_compare(before,after,verified=True,timing=ta and tb),
                frozen_coverage_verified=True,coverage=coverage,
                residency_contract_verified="keep_alive_s" in sa,
                gpu_residency_samples_verified=sa.get("residency_contract")==gpu.CONTRACT)

def compare_legacy(before,after):
    """Explicit historical analysis only; never qualifies for model ranking."""
    for k in KEYS:
        if k not in before or k not in after or before[k]!=after[k]:
            raise ValueError("unmatched legacy scope: "+k)
    return dict(_compare(before,after,verified=False,timing=False),
                frozen_coverage_verified=False)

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
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("baseline",nargs="?");p.add_argument("candidate",nargs="?");p.add_argument("--selftest",action="store_true");p.add_argument("--legacy-unverified",action="store_true");p.add_argument("--expected-suite-sha256");a=p.parse_args()
    if a.selftest:selftest()
    else:
        if not a.baseline or not a.candidate:p.error("two reports required")
        if not a.legacy_unverified and not a.expected_suite_sha256:
            p.error("strict comparison requires --expected-suite-sha256 from independent audit")
        try:
            before=load_report(a.baseline); after=load_report(a.candidate)
        except (OSError, ValueError):
            p.error("invalid report JSON or unreadable report")
        result=compare_legacy(before,after) if a.legacy_unverified else compare(
            before,after,expected_suite_sha256=a.expected_suite_sha256)
        print(json.dumps(result,sort_keys=True))
