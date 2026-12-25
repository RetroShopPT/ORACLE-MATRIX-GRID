"""Metadata-only wheel lock for the pinned llama.cpp converter (CP312 Windows x64).

No wheels are fetched or executed. Verify downloaded wheel bytes and embedded
METADATA against this lock before any separate, gated installation.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import time
import urllib.parse as u
import urllib.request as request
from email.parser import BytesParser
from html.parser import HTMLParser

try:
    from packaging.requirements import Requirement
    from packaging.specifiers import SpecifierSet
    from packaging.tags import sys_tags
    from packaging.utils import canonicalize_name, parse_wheel_filename
    from packaging.version import Version
except ImportError:
    from pip._vendor.packaging.requirements import Requirement
    from pip._vendor.packaging.specifiers import SpecifierSet
    from pip._vendor.packaging.tags import sys_tags
    from pip._vendor.packaging.utils import canonicalize_name, parse_wheel_filename
    from pip._vendor.packaging.version import Version

SOURCE_COMMIT = "7b923e60af99239b876f33c192b736623ab573cf"
ROOTS = ("torch==2.11.0+cpu", "numpy==2.2.6", "sentencepiece>=0.1.98,<0.3.0",
         "transformers==4.57.6", "gguf==0.19.0", "protobuf>=4.21.0,<5.0.0")
TORCH_FILE = "torch-2.11.0+cpu-cp312-cp312-win_amd64.whl"
TORCH_SHA = "1abeaa46fa7532ed35ed79146f4de5d7a9d4b30462c98052ea4ddfe781ea3eca"
ENV = dict(implementation_name="cpython", implementation_version="3.12.16",
           os_name="nt", platform_machine="AMD64", platform_release="11",
           platform_system="Windows", platform_version="10.0.26100",
           python_full_version="3.12.16", platform_python_implementation="CPython",
           python_version="3.12", sys_platform="win32", extra="")
HOSTS = {"pypi.org", "files.pythonhosted.org", "download.pytorch.org", "download-r2.pytorch.org"}
SHA = re.compile(r"[0-9a-f]{64}\Z")

def check(ok, reason):
    if not ok:
        raise ValueError(reason)

def sha(b):
    return hashlib.sha256(b).hexdigest()

def verified_url(url, hosts):
    p = u.urlsplit(url)
    check(p.scheme == "https" and p.hostname in hosts and not p.username and
          not p.password and p.port in (None, 443) and not p.query and not p.fragment, "untrusted_url")
    return url

class Redirect(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        verified_url(newurl, HOSTS)
        return super().redirect_request(req, fp, code, msg, headers, newurl)

class Fetch:
    def __init__(self):
        self.opener = request.build_opener(Redirect())
        self.count = self.bytes = 0
    def __call__(self, url, limit, accept=None):
        verified_url(url, HOSTS)
        check(self.count < 150 and self.bytes < 80 * 1024**2, "metadata_budget")
        headers = {"User-Agent":"converter-lock-metadata/1"}
        if accept:
            headers["Accept"] = accept
        with self.opener.open(request.Request(url, headers=headers), timeout=12) as response:
            verified_url(response.geturl(), HOSTS)
            data = response.read(limit+1)
        self.count += 1
        self.bytes += len(data)
        check(len(data) <= limit and self.bytes <= 80 * 1024**2, "metadata_budget")
        return data

class TorchIndex(HTMLParser):
    def __init__(self):
        super().__init__()
        self.matches = []
    def handle_starttag(self, tag, attrs):
        if tag != "a":
            return
        a = dict(attrs)
        link = u.urljoin("https://download.pytorch.org/whl/cpu/torch/", a.get("href",""))
        p = u.urlsplit(link)
        if u.unquote(p.path.rsplit("/",1)[-1]) == TORCH_FILE:
            fragment = dict(u.parse_qsl(p.fragment))
            self.matches.append(dict(filename=TORCH_FILE,url=u.urlunsplit(p._replace(fragment="")),
                hashes={"sha256":fragment.get("sha256")}, yanked="data-yanked" in a,
                **{"core-metadata":a.get("data-core-metadata",a.get("data-dist-info-metadata")),
                   "requires-python":a.get("data-requires-python")}))

def row_pin(row):
    """Metadata digest may be OTA-advertised as dict or HTML sha256=.
    A bare true/missing hash is not sufficient for a fully bound lock."""
    md = row.get("core-metadata", row.get("data-dist-info-metadata"))
    if isinstance(md, dict):
        md = md.get("sha256")
    elif isinstance(md, str) and md.startswith("sha256="):
        md = md[7:]
    else:
        md = None
    d = row.get("hashes", {}).get("sha256")
    check(isinstance(d,str) and SHA.fullmatch(d), "wheel_sha256_missing")
    check(isinstance(md,str) and SHA.fullmatch(md), "wheel_metadata_sha256_missing")
    return d,md

def parse_metadata(data, name, version, md_sha):
    check(sha(data) == md_sha, "metadata_sha256_mismatch")
    m = BytesParser().parsebytes(data, headersonly=True)
    check(len(m.get_all("Name",[])) == len(m.get_all("Version",[])) == 1, "metadata_identity")
    check(canonicalize_name(m["Name"]) == name and Version(m["Version"]) == version, "metadata_identity")
    py = m.get("Requires-Python")
    check(py is None or SpecifierSet(py).contains(ENV["python_full_version"]), "metadata_python")
    deps = [str(Requirement(v)) for v in m.get_all("Requires-Dist", [])]
    return deps

def active(req, extras=()):
    return req.marker is None or any(req.marker.evaluate(dict(ENV, extra=e)) for e in ("", *extras))

def constraints(roots, chosen):
    """Compute full active root/transitive requirements, re-expanding extras."""
    needs = {}
    extras = {}
    todo = [Requirement(x) for x in roots]
    expanded = set()
    while todo:
        r = todo.pop()
        if not active(r):  # transitive markers already evaluated at their parent
            continue
        check(not r.url, "direct_dependency_disallowed")
        n = canonicalize_name(r.name)
        needs.setdefault(n,set()).add(str(r.specifier))
        ex = extras.setdefault(n,set())
        ex.update(canonicalize_name(e) for e in r.extras)
        if n in chosen:
            k = n,tuple(sorted(ex))
            if k not in expanded:
                expanded.add(k)
                for d in map(Requirement, chosen[n]["requires_dist"]):
                    if active(d, ex):
                        d.marker = None
                        todo.append(d)
    return needs

def solve(roots, provider, limit=180):
    calls=0
    def visit(chosen):
        nonlocal calls
        calls+=1
        check(calls<=limit, "resolution_budget")
        needs=constraints(roots,chosen)
        for n,ranges in needs.items():
            if n in chosen and not all(SpecifierSet(s).contains(chosen[n]["version"]) for s in ranges):
                return None
        missing=sorted(set(needs)-chosen.keys(), key=lambda n:(not any(s.startswith("==") for s in needs[n]),n))
        if not missing:
            return chosen
        n=missing[0]
        for c in provider(n, needs[n]):
            answer=visit(dict(chosen, **{n:c}))
            if answer is not None:
                return answer
        return None
    result=visit({})
    check(result is not None, "no_compatible_metadata_closure")
    return result

class Index:
    def __init__(self, fetch, tags):
        self.fetch=fetch
        self.tags={t:i for i,t in enumerate(tags)}
        self.rows={}
        self.cache={}
    def candidates(self,n,ranges):
        if n not in self.rows:
            if n == "torch":
                parser=TorchIndex()
                parser.feed(self.fetch("https://download.pytorch.org/whl/cpu/torch/",8*1024**2).decode("utf-8"))
                check(len(parser.matches)==1,"torch_index_identity")
                rows=parser.matches
            else:
                doc=json.loads(self.fetch("https://pypi.org/simple/"+n+"/",12*1024**2,"application/vnd.pypi.simple.v1+json"))
                check(canonicalize_name(doc["name"])==n,"index_identity")
                rows=doc["files"]
            self.rows[n]=rows
        eligible=[]
        for row in self.rows[n]:
            f=row["filename"]
            if not f.endswith(".whl") or row.get("yanked"): continue
            try:
                name,version,_,tags=parse_wheel_filename(f)
            except ValueError:
                continue
            common=tags & self.tags.keys()
            if name!=n or not common or version.is_prerelease or not all(SpecifierSet(s).contains(version) for s in ranges): continue
            py=row.get("requires-python")
            if py and not SpecifierSet(py).contains(ENV["python_full_version"]): continue
            eligible.append((version,-min(self.tags[t] for t in common),f,row))
        # One wheel per version, favor native tag; at most 8 versions per package.
        seen=set()
        for version,_,f,row in sorted(eligible,key=lambda x:x[:3],reverse=True):
            if version in seen: continue
            seen.add(version)
            if len(seen)>8: break
            if f not in self.cache:
                try:
                    d,md=row_pin(row)
                    if n=="torch":
                        check(d==TORCH_SHA and f==TORCH_FILE,"torch_cpu_pin")
                    url=verified_url(row["url"],{"download.pytorch.org","download-r2.pytorch.org"} if n=="torch" else {"files.pythonhosted.org"})
                    check(u.unquote(u.urlsplit(url).path.rsplit("/",1)[-1])==f,"filename_url")
                    data=self.fetch(url+".metadata",512*1024)
                    deps=parse_metadata(data,n,version,md)
                    self.cache[f]=dict(name=n,version=str(version),filename=f,url=url,sha256=d,
                        metadata_sha256=md,requires_dist=deps)
                except (ValueError,OSError) as exc:
                    self.cache[f]=None
                    print("metadata_rejected",n, str(exc)[:160],file=sys.stderr,flush=True)
            if self.cache[f] is not None:
                yield self.cache[f]

def live():
    import platform
    check(sys.platform=="win32" and platform.machine().upper()=="AMD64" and
          platform.python_version()==ENV["python_full_version"],"target_environment_mismatch")
    started=time.monotonic()
    f=Fetch()
    index=Index(f,sys_tags())
    chosen=solve(ROOTS,index.candidates)
    return dict(schema=1,source_commit=SOURCE_COMMIT,environment=ENV,roots=ROOTS,
                wheels=[chosen[n] for n in sorted(chosen)],metadata_requests=f.count,
                metadata_bytes=f.bytes,seconds=time.monotonic()-started,
                wheel_bytes_verified=False,installed=False,converter_executed=False)

if __name__=="__main__":
    print(json.dumps(live(),sort_keys=True))
