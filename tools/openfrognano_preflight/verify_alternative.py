"""Independently verify alternate converter metadata and a paired OSV snapshot.

This is not pip installation, binary integrity, license clearance or runtime
compatibility. All network payloads contain public package/version coordinates.
"""
import json
import os
import sys
import time
from pathlib import Path
from collections import Counter, deque
from pip._vendor.packaging.markers import default_environment
from pip._vendor.packaging.requirements import Requirement
from pip._vendor.packaging.tags import sys_tags
from pip._vendor.packaging.utils import canonicalize_name, parse_wheel_filename
from pip._vendor.packaging.version import Version
from converter_lock import ENV, ROOTS, SOURCE_COMMIT, check, sha, sys_tags as resolver_tags
from converter_alternative import ALTERNATIVE, coordinates
from converter_clearance import coordinates as original_coordinates, real_osv

def verify_graph(roots, rows, tags, actual, expected):
    by_name={}
    for row in rows:
        n,v,_,wheel_tags=parse_wheel_filename(row["filename"])
        check(n==row["name"] and str(v)==row["version"] and n not in by_name
              and bool(wheel_tags & tags),"independent_wheel_identity")
        by_name[n]=row
    reachable=set()
    contexts=set()
    queue=deque((Requirement(r), ("",)) for r in roots)
    marker_count=0; active_count=0; extras_count=0
    while queue:
        req, parent_extras=queue.popleft()
        if req.marker is not None:
            measured=[]
            for e in parent_extras:
                result=req.marker.evaluate(dict(actual,extra=e))
                check(result==req.marker.evaluate(dict(expected,extra=e)),
                      "independent_marker_mismatch")
                marker_count+=1
                measured.append(result)
            if not any(measured):
                continue
        name=canonicalize_name(req.name)
        check(not req.url and name in by_name,"independent_dependency_missing")
        check(req.specifier.contains(by_name[name]["version"]), "independent_version_conflict:"+name)
        active_count+=1
        reachable.add(name)
        # Expand the base and each requested extra at most once.
        # Unlike the resolver, traverse one context at a time.
        for extra in ("",*sorted(canonicalize_name(e) for e in req.extras)):
            key=name,extra
            if key in contexts: continue
            contexts.add(key)
            extras_count+=bool(extra)
            for dependency in by_name[name]["requires_dist"]:
                queue.append((Requirement(dependency),(extra,)))
    check(reachable==set(by_name),"independent_unreachable_wheel")
    return dict(wheels=len(rows),wheel_tags_compatible=len(rows),active_requirements_checked=active_count,
                marker_decisions_checked=marker_count,marker_mismatches=0,expanded_extra_contexts=extras_count)

def direct_root_deviations(roots, rows):
    pins={r["name"]:r["version"] for r in rows}
    return sorted(str(r) for r in map(Requirement,roots)
                  if canonicalize_name(r.name) not in pins or
                  not r.specifier.contains(pins[canonicalize_name(r.name)]))

def paired(original, candidate, tags, osv):
    base=original_coordinates(original)
    alt=coordinates(candidate,tags)
    combined=list(dict.fromkeys([*base,*alt]))
    result,digest=osv(combined)
    check(set(result)==set(combined),"paired_advisory_incomplete")
    def group(coords):
        by_name={}
        for n,v in coords:
            by_name.setdefault(n,set()).update(result[n,v])
        return dict(packages=len(by_name),queried_coordinates=len(coords),
                    packages_with_advisories=sum(bool(ids) for ids in by_name.values()),
                    advisory_id_count=len({i for ids in by_name.values() for i in ids}),
                    affected={n:sorted(ids) for n,ids in by_name.items() if ids})
    return dict(unique_queries=len(combined),response_sha256=digest,baseline=group(base),candidate=group(alt))

def read_bound(path,digest):
    raw=Path(path).read_bytes()
    check(sha(raw)==digest,"report_digest_mismatch")
    return json.loads(raw)

def main():
    old=read_bound(sys.argv[1],sys.argv[2])
    new=read_bound(sys.argv[3],sys.argv[4])
    check(old["source_commit"]==new["source_commit"]==SOURCE_COMMIT and
          tuple(old["roots"])==ROOTS and tuple(new["experimental_roots"])==ALTERNATIVE and
          new["resolution"]["status"]=="metadata_closure","lock_identity")
    check(all(new[k] is False for k in ("installed","converter_executed","wheel_bytes_verified",
          "wheel_download_authorized","upstream_compatibility_verified")),"unexpected_stage_state")
    tags=set(sys_tags())
    actual=default_environment()
    check(all(actual[k]==ENV[k] for k in ("implementation_name","implementation_version","os_name","platform_system","python_full_version","sys_platform")) and actual["platform_machine"].upper()=="AMD64","actual_target_mismatch")
    t=time.monotonic()
    graph=verify_graph(ALTERNATIVE,new["wheels"],tags,actual,ENV)
    graph["original_direct_root_deviations"]=direct_root_deviations(ROOTS,new["wheels"])
    clearance=new["clearance"]
    check(clearance["advisory_complete"] and
          {(x["name"],x["version"]) for x in clearance["rows"]}==
          {(x["name"],x["version"]) for x in new["wheels"]} and
          len(clearance["rows"])==len(new["wheels"]) and
          all(r["metadata_valid"] for r in clearance["rows"]),"metadata_clearance_binding")
    graph["license_decisions"]=dict(Counter(r["decision"] for r in clearance["rows"]))
    score=paired(old["wheels"],new["wheels"],set(resolver_tags()),real_osv)
    report=dict(schema=1,baseline_lock_sha256=sys.argv[2],candidate_report_sha256=sys.argv[4],
                graph=graph,paired_advisory=score,seconds=time.monotonic()-t,
                wheel_download_authorized=False,converter_compatibility_verified=False)
    with Path(sys.argv[5]).open("x",encoding="utf-8") as f:
        json.dump(report,f,indent=2,sort_keys=True)
        f.flush();os.fsync(f.fileno())
    print(json.dumps(report,sort_keys=True))

if __name__=="__main__":main()
