"""Bounded metadata-only experiment, separate from the pinned converter lock.

Security-version floors are hypotheses from reviewed advisory fix versions,
not proof of security or compatibility. No artifact body or install is allowed.
"""
import json
import os
import platform
import sys
import time
import urllib.parse as u
from html.parser import HTMLParser
from pathlib import Path

from converter_lock import (ENV, ROOTS, SOURCE_COMMIT, Fetch, Index, Requirement,
    SpecifierSet, Version, canonicalize_name, parse_wheel_filename, sys_tags,
    verified_url, row_pin, parse_metadata, constraints, check, sha)
from converter_clearance import real_osv, declared_license, decision

ALTERNATIVE = (
    "torch>=2.13,<3", "transformers>=5.25,<6", "protobuf>=5.29.6,<8",
    "setuptools>=84.1", "numpy==2.2.6", "gguf==0.19.0",
    "sentencepiece>=0.1.98,<0.3.0",
)
BASE = "https://download.pytorch.org/whl/cpu/torch/"
CPU_HOSTS = {"download.pytorch.org", "download-r2.pytorch.org"}
PRIORITY = {n:i for i,n in enumerate(("torch","transformers","protobuf","setuptools","numpy","gguf","sentencepiece"))}

def cpu_row(row, tags):
    name, v, _, wheel_tags = parse_wheel_filename(row["filename"])
    check(name=="torch" and v.local=="cpu" and not v.is_prerelease and
          not v.is_devrelease and not row.get("yanked"), "not_stable_cpu")
    check(any(t.interpreter=="cp312" and t.abi=="cp312" and
              t.platform=="win_amd64" and t in tags for t in wheel_tags), "not_native_target")
    url=verified_url(row["url"], CPU_HOSTS)
    p=u.urlsplit(url)
    check(p.path.startswith("/whl/cpu/") and
          u.unquote(p.path.rsplit("/",1)[-1])==row["filename"],"not_cpu_path")
    py=row.get("requires-python")
    check(not py or SpecifierSet(py).contains(ENV["python_full_version"]),"python_version")
    d,m=row_pin(row)
    return v,d,m

class CPUIndex(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows=[]
    def handle_starttag(self,tag,attrs):
        if tag!="a": return
        a=dict(attrs)
        link=u.urljoin(BASE,a.get("href",""))
        p=u.urlsplit(link)
        filename=u.unquote(p.path.rsplit("/",1)[-1])
        if filename.startswith("torch-") and filename.endswith(".whl"):
            self.rows.append(dict(filename=filename,url=u.urlunsplit(p._replace(fragment="")),
                hashes={"sha256":dict(u.parse_qsl(p.fragment)).get("sha256")},
                yanked="data-yanked" in a,
                **{"core-metadata":a.get("data-core-metadata",a.get("data-dist-info-metadata")),
                   "requires-python":a.get("data-requires-python")}))

class AlternativeIndex(Index):
    def __init__(self,fetch,tags):
        super().__init__(fetch,tags)
        self.observed={}
        self.cpu_catalog={}
    def candidates(self,n,ranges):
        seen=self.observed.setdefault(n,set())
        if n!="torch":
            for row in super().candidates(n,ranges):
                seen.add(row["version"])
                yield row
            return
        if n not in self.rows:
            parser=CPUIndex()
            parser.feed(self.fetch(BASE,8*1024**2).decode("utf-8"))
            rows=[]
            for row in parser.rows:
                try:
                    v,_,_=cpu_row(row,self.tags)
                except ValueError as exc:
                    # Only report relevant native-version failures, not other platforms.
                    try:
                        name,v,_,ts=parse_wheel_filename(row["filename"])
                        if name=="torch" and v.local=="cpu" and ts & self.tags.keys():
                            self.cpu_catalog.setdefault(str(v),str(exc))
                    except ValueError: pass
                    continue
                self.cpu_catalog[str(v)]="hash_bound_metadata"
                rows.append(row)
            self.rows[n]=rows
        eligible=[]
        for row in self.rows[n]:
            v,d,m=cpu_row(row,self.tags)
            if all(SpecifierSet(s).contains(v) for s in ranges):
                eligible.append((v,row,d,m))
        used=set()
        for v,row,d,m in sorted(eligible,key=lambda a:a[0],reverse=True):
            if v in used: continue
            used.add(v)
            if len(used)>8: break
            f=row["filename"]
            if f not in self.cache:
                try:
                    data=self.fetch(row["url"]+".metadata",512*1024)
                    self.cache[f]=dict(name=n,version=str(v),filename=f,url=row["url"],
                        sha256=d,metadata_sha256=m,requires_dist=parse_metadata(data,n,v,m))
                except (ValueError,OSError) as exc:
                    self.cache[f]=None
                    self.cpu_catalog[str(v)]="sidecar_rejected:"+str(exc)[:120]
            if self.cache[f] is not None:
                seen.add(str(v))
                yield self.cache[f]

def resolve(roots,provider,limit=180):
    visits=0
    conflicts={}
    def visit(chosen):
        nonlocal visits
        visits+=1
        check(visits<=limit,"resolution_budget")
        needs=constraints(roots,chosen)
        for n,ranges in sorted(needs.items()):
            if n in chosen and not all(SpecifierSet(s).contains(chosen[n]["version"]) for s in ranges):
                conflicts[n]=sorted(ranges)
                return None
        missing=sorted(set(needs)-chosen.keys(),key=lambda n:(PRIORITY.get(n,100),n))
        if not missing: return chosen
        n=missing[0]
        found=False
        for c in provider(n,needs[n]):
            found=True
            answer=visit(dict(chosen,**{n:c}))
            if answer is not None: return answer
        if not found: conflicts[n]=sorted(needs[n])
        return None
    try:
        answer=visit({})
        status="metadata_closure" if answer is not None else "no_closure_in_bounded_search"
    except (ValueError,OSError) as exc:
        answer=None
        status="resolution_incomplete:"+str(exc)[:160]
    return answer,dict(status=status,visits=visits,conflicts=conflicts)

def coordinates(pins,tags):
    out=[]
    seen=set()
    for r in pins:
        n,v=r["name"],Version(r["version"])
        name,wv,_,ts=parse_wheel_filename(r["filename"])
        check(name==n==canonicalize_name(n) and v==wv and str(v)==r["version"] and
              n not in seen and bool(ts & set(tags)) and not v.is_prerelease,"coordinate_binding")
        seen.add(n)
        row=dict(r,hashes={"sha256":r["sha256"]},
                 **{"core-metadata":{"sha256":r["metadata_sha256"]}})
        if n=="torch": cpu_row(row,tags)
        else:
            row_pin(row)
            path=u.urlsplit(verified_url(r["url"],{"files.pythonhosted.org"})).path
            check(u.unquote(path.rsplit("/",1)[-1])==r["filename"],"filename_url")
        out.append((n,str(v)))
        if v.local is not None: out.append((n,v.public))
    return out

def review(pins,tags,fetch,osv):
    coords=coordinates(pins,tags)
    try:
        result,digest=osv(coords)
        check(set(result)==set(coords),"osv_incomplete")
        complete=True
    except (ValueError,OSError,TypeError,KeyError):
        result={};digest=None;complete=False
    rows=[]
    for r in pins:
        ids=sorted({x for (n,v),vv in result.items() if n==r["name"] for x in vv})
        try:
            raw=fetch(r["url"]+".metadata",512*1024)
            license=declared_license(raw,r)
            valid=True
        except (ValueError,OSError,TypeError,KeyError):
            license={};valid=False
        rows.append(dict(name=r["name"],version=r["version"],advisory_ids=ids,
            license_status=license.get("status"),metadata_valid=valid,
            decision=decision(license.get("status"),ids,complete,valid)))
    return dict(advisory_complete=complete,osv_response_sha256=digest,
                query_count=len(coords),rows=rows)

def live():
    check(sys.platform=="win32" and platform.machine().upper()=="AMD64" and
          platform.python_version()==ENV["python_full_version"],"target_environment_mismatch")
    t=time.monotonic()
    f=Fetch()
    tags=list(sys_tags())
    index=AlternativeIndex(f,tags)
    # Probe the same root families one time each to identify unavailable
    # floor versions independently of the dependency solver.
    probes={}
    for req in map(Requirement,ALTERNATIVE):
        n=canonicalize_name(req.name)
        try:
            item=next(index.candidates(n,{str(req.specifier)}),None)
            probes[n]=dict(version=item["version"],requires_dist=item["requires_dist"]) if item else None
        except (ValueError,OSError) as exc:
            probes[n]={"error":str(exc)[:160]}
    unavailable=[n for n,p in probes.items() if not p or "error" in p]
    if unavailable:
        chosen=None
        resolution=dict(status="root_unavailable_or_unverified",unavailable=unavailable,visits=0,conflicts={})
    else:
        chosen,resolution=resolve(ALTERNATIVE,index.candidates)
    pins=[chosen[n] for n in sorted(chosen)] if chosen else []
    clearance=review(pins,tags,f,real_osv) if pins else None
    return dict(schema=1,source_commit=SOURCE_COMMIT,original_roots=ROOTS,
        experimental_roots=ALTERNATIVE,root_probes=probes,resolution=resolution,
        cpu_catalog=index.cpu_catalog,observed_versions={n:sorted(v) for n,v in index.observed.items()},
        wheels=pins,clearance=clearance,metadata_requests=f.count,metadata_bytes=f.bytes,
        seconds=time.monotonic()-t,wheel_download_authorized=False,wheel_bytes_verified=False,
        installed=False,converter_executed=False,upstream_compatibility_verified=False)

def main():
    report=live()
    with Path(sys.argv[1]).open("x",encoding="utf-8") as file:
        json.dump(report,file,indent=2,sort_keys=True)
        file.flush();os.fsync(file.fileno())
    print(json.dumps({k:v for k,v in report.items() if k not in ("cpu_catalog","wheels","root_probes","clearance")},sort_keys=True))
    print("root_versions",json.dumps({n:(p.get("version",p.get("error")) if p else None) for n,p in report["root_probes"].items()}))
    if report["clearance"]:
        c=report["clearance"]
        print("clearance",json.dumps(c,sort_keys=True))

if __name__=="__main__": main()
