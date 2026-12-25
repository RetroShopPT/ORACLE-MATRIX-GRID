"""Read-only, fail-closed clearance review of exact converter wheel pins.

Only public package coordinates and public metadata are sent to indexes/OSV.
No wheel body, installation, inference or license/legal approval is performed.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from email.parser import BytesParser
from pathlib import Path

from converter_lock import Fetch, SHA, TORCH_FILE, TORCH_SHA, Version, canonicalize_name, check, verified_url

OSV_URL = "https://api.osv.dev/v1/querybatch"
# Recognition of declarations only; not a legal determination.
RECOGNIZED = {
    "MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC", "PSF-2.0",
    "Python-2.0", "MPL-2.0", "0BSD", "Unlicense", "Zlib", "CC0-1.0"
}
CLASSIFIERS = {
    "MIT License":"MIT", "Apache Software License":"Apache-2.0",
    "BSD License":"BSD-variant-unspecified", "Python Software Foundation License":"PSF-2.0",
    "Mozilla Public License 2.0 (MPL 2.0)":"MPL-2.0",
    "ISC License (ISCL)":"ISC", "The Unlicense (Unlicense)":"Unlicense"
}
LEGACY = {"MIT License":"MIT", "Apache 2.0":"Apache-2.0", "Apache License 2.0":"Apache-2.0",
          "Apache License, Version 2.0":"Apache-2.0", "BSD 3-Clause":"BSD-3-Clause",
          "BSD-3-Clause License":"BSD-3-Clause", "BSD":"BSD-variant-unspecified"}

def h(b):
    return hashlib.sha256(b).hexdigest()

def coordinates(pins):
    seen=set()
    out=[]
    for row in pins:
        name=row["name"]
        version=row["version"]
        check(name == canonicalize_name(name) and name not in seen and re.fullmatch(r"[a-z0-9][a-z0-9-]*",name), "coordinate")
        seen.add(name)
        check(str(Version(version)) == version,"version")
        check(isinstance(row["sha256"],str) and SHA.fullmatch(row["sha256"]),"wheel_digest")
        check(isinstance(row["metadata_sha256"],str) and SHA.fullmatch(row["metadata_sha256"]),"metadata_digest")
        hosts={"download-r2.pytorch.org","download.pytorch.org"} if name=="torch" else {"files.pythonhosted.org"}
        verified_url(row["url"],hosts)
        check(urllib.parse.unquote(urllib.parse.urlsplit(row["url"]).path.rsplit("/",1)[-1])==row["filename"],"filename")
        if name=="torch":
            check(row["filename"]==TORCH_FILE and row["sha256"]==TORCH_SHA and version=="2.11.0+cpu","torch_cpu_pin")
        out.append((name,version))
        # Local-build suffix is not universally represented in advisory indexes.
        if Version(version).local is not None:
            out.append((name,Version(version).public))
    return out

def query_payload(coords):
    return {"queries":[{"package":{"ecosystem":"PyPI","name":n},"version":v} for n,v in coords]}

def parse_osv(raw, coords):
    doc=json.loads(raw)
    check(isinstance(doc,dict) and isinstance(doc.get("results"),list),"osv_schema")
    check(len(doc["results"])==len(coords),"osv_result_count")
    result={}
    for (n,v),item in zip(coords,doc["results"]):
        check(isinstance(item,dict) and set(item)<= {"vulns","next_page_token"} and not item.get("next_page_token"),"osv_incomplete")
        vv=item.get("vulns",[])
        check(isinstance(vv,list),"osv_vulns")
        ids=[]
        for x in vv:
            check(isinstance(x,dict) and isinstance(x.get("id"),str) and re.fullmatch(r"[A-Za-z0-9_.:-]{1,160}",x["id"]),"osv_id")
            ids.append(x["id"])
        result[(n,v)]=sorted(set(ids))
    return result

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise ValueError("osv_redirect")

def real_osv(coords):
    req=urllib.request.Request(OSV_URL,data=json.dumps(query_payload(coords),separators=(",",":")).encode(),
          headers={"Content-Type":"application/json","User-Agent":"converter-clearance/1"},method="POST")
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=25) as r:
        check(r.geturl()==OSV_URL and r.status==200,"osv_http")
        raw=r.read(1024*1024+1)
    check(len(raw)<=1024*1024,"osv_budget")
    return parse_osv(raw,coords),h(raw)

def declared_license(raw,row):
    check(h(raw)==row["metadata_sha256"],"metadata_digest_mismatch")
    m=BytesParser().parsebytes(raw,headersonly=True)
    check(len(m.get_all("Name",[]))==len(m.get_all("Version",[]))==1 and
          canonicalize_name(m["Name"])==row["name"] and Version(m["Version"])==Version(row["version"]),"metadata_identity")
    expressions=m.get_all("License-Expression",[])
    legacy=m.get_all("License",[])
    classifiers=[x.split(" :: ")[-1] for x in m.get_all("Classifier",[]) if x.startswith("License ::")]
    files=m.get_all("License-File",[])
    # Long legacy texts are not copied into logs.
    short=[x.strip() for x in legacy if len(x.strip())<=120 and "\n" not in x.strip()]
    declarations=set()
    for x in short:
        if x in RECOGNIZED: declarations.add(x)
        elif x in LEGACY: declarations.add(LEGACY[x])
    for c in classifiers:
        if c in CLASSIFIERS: declarations.add(CLASSIFIERS[c])
    # SPDX expressions with AND/OR/WITH require specific review; do not simplify.
    expression=expressions[0].strip() if len(expressions)==1 else None
    if expression in RECOGNIZED:
        # Legacy classifiers are deprecated with SPDX; conflicting declarations still need review.
        status="recognized_declaration" if declarations<= {expression,"BSD-variant-unspecified"} and not ("BSD-variant-unspecified" in declarations and not expression.startswith("BSD-")) else "ambiguous"
    elif expressions:
        status="expression_review_required"
    elif len(declarations)==1 and next(iter(declarations)) in RECOGNIZED:
        status="recognized_declaration"
    elif len(declarations)>1:
        status="ambiguous"
    else:
        status="review_required"
    return {"expression":expression,"legacy_short":short,"classifiers":classifiers,"recognized":sorted(declarations),
            "license_files_declared":len(files),"status":status}

def decision(license_status, ids, advisory_complete, metadata_valid):
    if not metadata_valid: return "blocked_metadata"
    if not advisory_complete: return "blocked_advisory_unknown"
    if ids: return "blocked_advisory_review"
    if license_status!="recognized_declaration": return "blocked_license_review"
    return "eligible_for_artifact_verification"

def qualify(pins, fetch, osv):
    coords=coordinates(pins)
    started=time.monotonic()
    try:
        by_coord,osv_sha=osv(coords)
        check(set(by_coord)==set(coords),"osv_incomplete")
        advisory_complete=True
        osv_error=None
    except (OSError,ValueError,TypeError,KeyError) as exc:
        by_coord={};osv_sha=None;advisory_complete=False;osv_error=type(exc).__name__+": "+str(exc)[:160]
    rows=[]
    for row in pins:
        name,version=row["name"],row["version"]
        versions=[v for n,v in coords if n==name]
        advisory_ids=sorted({x for v in versions for x in by_coord.get((name,v),[])})
        result={"name":name,"version":version,"advisory_query_versions":versions,"advisory_ids":advisory_ids,
                "advisory_complete":advisory_complete,"metadata_valid":False}
        try:
            raw=fetch(row["url"]+".metadata",512*1024)
            result["license"]=declared_license(raw,row)
            result["metadata_valid"]=True
        except (OSError,ValueError,TypeError,KeyError) as exc:
            result["error"]=type(exc).__name__+": "+str(exc)[:160]
        result["decision"]=decision(result.get("license",{}).get("status"),advisory_ids,advisory_complete,result["metadata_valid"])
        rows.append(result)
    return {"schema":1,"advisory_source":OSV_URL,"osv_response_sha256":osv_sha,"osv_error":osv_error,
            "advisory_query_count":len(coords),"advisory_complete":advisory_complete,
            "rows":rows,"elapsed_seconds":time.monotonic()-started,
            "wheel_download_authorized":False,"wheel_bytes_verified":False,"installed":False}

def main():
    lock=Path(sys.argv[1])
    raw=lock.read_bytes()
    check(h(raw)==sys.argv[2],"lock_sha256_mismatch")
    doc=json.loads(raw)
    f=Fetch()
    result=qualify(doc["wheels"],f,real_osv)
    result.update(lock_sha256=h(raw),metadata_bytes=f.bytes,metadata_requests=f.count)
    # Exclusive durable checkpoint. Do not silently overwrite an earlier observation.
    dest=Path(sys.argv[3])
    with dest.open("x",encoding="utf-8") as out:
        json.dump(result,out,sort_keys=True,indent=2)
        out.flush()
        import os
        os.fsync(out.fileno())
    print(json.dumps(result,sort_keys=True))

if __name__=="__main__":
    main()
