import unittest
from converter_alternative import (CPUIndex,cpu_row,coordinates,resolve,review,
    ALTERNATIVE,AlternativeIndex,BASE)
from converter_lock import parse_wheel_filename,SpecifierSet,sha

def torch_row(v="2.13.0+cpu", suffix="cp312-cp312-win_amd64", host="download-r2.pytorch.org", path="/whl/cpu/"):
    f=f"torch-{v}-{suffix}.whl"
    return dict(filename=f,url=f"https://{host}{path}"+f.replace("+","%2B"),
        hashes={"sha256":"a"*64}, **{"core-metadata":"sha256="+"b"*64})

TAGS=parse_wheel_filename(torch_row()["filename"])[3]

def item(n,v,*deps): return dict(name=n,version=v,requires_dist=list(deps))
def provider(db):
    return lambda n,ranges:(c for c in db.get(n,[]) if all(SpecifierSet(s).contains(c["version"]) for s in ranges))

class AlternativeTests(unittest.TestCase):
    def test_cpu_native_and_bound(self):
        r=torch_row()
        self.assertEqual(str(cpu_row(r,TAGS)[0]),"2.13.0+cpu")
        parser=CPUIndex()
        parser.feed('<a href="'+r["url"]+'#sha256='+"a"*64+'" data-dist-info-metadata="sha256='+"b"*64+'">x</a>')
        self.assertEqual(cpu_row(parser.rows[0],TAGS),cpu_row(r,TAGS))
    def test_exclude_wrong_cpu_artifacts(self):
        for r in (torch_row("2.13.0+cu129"),torch_row("2.13.0rc1+cpu"),
                  torch_row(suffix="cp313-cp313-win_amd64"),torch_row(suffix="cp312-cp312-win_arm64"),
                  torch_row(host="example.org"),torch_row(path="/whl/cu129/"),
                  dict(torch_row(),yanked=True),dict(torch_row(),**{"core-metadata":True}),
                  dict(torch_row(),**{"requires-python":">=3.13"})):
            with self.assertRaises(ValueError): cpu_row(r,TAGS)
    def test_old_dependency_conflict_vs_alternative(self):
        db={"torch":[item("torch","2.11.0+cpu","setuptools<82"),item("torch","2.13.0+cpu","setuptools>=84")],
            "setuptools":[item("setuptools","84.1.0")]}
        old,report=resolve(("torch==2.11.0+cpu","setuptools>=84.1"),provider(db))
        self.assertIsNone(old)
        self.assertEqual(report["conflicts"]["setuptools"],["<82",">=84.1"])
        new,report=resolve(("torch>=2.13,<3","setuptools>=84.1"),provider(db))
        self.assertEqual(new["torch"]["version"],"2.13.0+cpu")
        self.assertEqual(report["status"],"metadata_closure")
    def test_bounded_and_backtrack(self):
        db={"torch":[item("torch","2.14.0+cpu","setuptools<82"),item("torch","2.13.0+cpu","setuptools>=84")],
            "setuptools":[item("setuptools","84.1.0")]}
        new,_=resolve(("torch>=2.13,<3","setuptools>=84.1"),provider(db))
        self.assertEqual(new["torch"]["version"],"2.13.0+cpu")
        none,report=resolve(("torch>=2.13,<3","setuptools>=84.1"),provider(db),limit=1)
        self.assertIsNone(none);self.assertIn("resolution_budget",report["status"])
    def test_alternate_coordinate_and_osv(self):
        r=torch_row()
        raw=b"Name: torch\nVersion: 2.13.0+cpu\nLicense-Expression: BSD-3-Clause\n\n"
        pin=dict(name="torch",version="2.13.0+cpu",filename=r["filename"],url=r["url"],sha256="a"*64,metadata_sha256=sha(raw))
        c=coordinates([pin],TAGS)
        self.assertEqual(c,[("torch","2.13.0+cpu"),("torch","2.13.0")])
        good=review([pin],TAGS,lambda *_:raw,lambda c:({k:[] for k in c},"a"*64))
        self.assertEqual(good["rows"][0]["decision"],"eligible_for_artifact_verification")
        bad=review([pin],TAGS,lambda *_:raw,lambda c:({c[0]:[]},"a"*64))
        self.assertEqual(bad["rows"][0]["decision"],"blocked_advisory_unknown")
        bad=review([pin],TAGS,lambda *_:raw,lambda c:({c[0]:[],c[1]:["GHSA-test"]},"a"*64))
        self.assertEqual(bad["rows"][0]["decision"],"blocked_advisory_review")
        for p in (dict(pin,version="2.14"),dict(pin,sha256="invalid"),dict(pin,url="https://example.org/a")):
            with self.assertRaises(ValueError): coordinates([p],TAGS)
    def test_index_metadata_only(self):
        r=torch_row()
        raw=b"Name: torch\nVersion: 2.13.0+cpu\nRequires-Dist: setuptools>=84\n\n"
        calls=[]
        html='<a href="'+r["url"]+'#sha256='+"a"*64+'" data-core-metadata="sha256='+sha(raw)+'">x</a>'
        def fetch(url,*args):
            calls.append(url)
            if url==BASE:return html.encode()
            if url==r["url"]+".metadata":return raw
            self.fail("unexpected fetch")
        index=AlternativeIndex(fetch,TAGS)
        rows=list(index.candidates("torch",{">=2.13,<3"}))
        self.assertEqual(rows[0]["requires_dist"],["setuptools>=84"])
        self.assertEqual(calls,[BASE,r["url"]+".metadata"])

if __name__=="__main__":unittest.main()
