import json, hashlib, sys, pathlib
from pip._vendor.packaging.markers import default_environment
from pip._vendor.packaging.requirements import Requirement
from pip._vendor.packaging.utils import canonicalize_name, parse_wheel_filename
from pip._vendor.packaging.tags import sys_tags
p=pathlib.Path(__file__).parent
j=json.loads((p/"converter-lock-metadata-20261225T09.json").read_text(encoding="utf-8"))
pin=json.loads((p/"converter-lock-cp312-win-amd64.json").read_text(encoding="utf-8"))
actual=default_environment()
w={x["name"]:x for x in j["wheels"]}
tags=set(sys_tags())
active=0; marker_count=0; diff=0; reachable=set(); queue=list(map(Requirement,j["roots"]))
assert len(w)==len(j["wheels"])==len(pin["wheels"])
for row in pin["wheels"]:
    assert row=={k:v for k,v in w[row["name"]].items() if k!="requires_dist"}
    _,_,_,wtags=parse_wheel_filename(row["filename"])
    assert wtags & tags
while queue:
    r=queue.pop()
    name=canonicalize_name(r.name)
    assert not r.url and not r.extras
    assert name in w and r.specifier.contains(w[name]["version"])
    active+=1
    if name in reachable: continue
    reachable.add(name)
    for dependency in w[name]["requires_dist"]:
        d=Requirement(dependency)
        if d.marker is not None:
            marker_count+=1
            a=d.marker.evaluate(dict(actual,extra=""))
            b=d.marker.evaluate(dict(j["environment"],extra=""))
            diff+=a!=b
            if not a: continue
        queue.append(d)
assert reachable==w.keys() and diff==0
print(json.dumps({"wheel_count":len(w),"active_requirements_checked":active,"marker_decisions_checked":marker_count,"marker_mismatches":diff,"wheel_tags_compatible":len(w),"lock_sha256":hashlib.sha256((p/"converter-lock-cp312-win-amd64.json").read_bytes()).hexdigest()}))
