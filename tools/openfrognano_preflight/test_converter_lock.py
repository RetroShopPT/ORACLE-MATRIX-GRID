import unittest
from converter_lock import (ROOTS, TORCH_FILE, TORCH_SHA, Version, Requirement,
    SHA, row_pin, sha, parse_metadata, solve, constraints, active, verified_url, TorchIndex)

def candidate(name,version,*deps):
    return dict(name=name,version=version,requires_dist=list(deps))

class LockTests(unittest.TestCase):
    def test_digest_and_binding(self):
        data=b"Metadata-Version: 2.1\nName: demo\nVersion: 1.0\nRequires-Python: >=3.12\nRequires-Dist: dep>=2\n\n"
        self.assertEqual(parse_metadata(data,"demo",Version("1.0"),sha(data)),["dep>=2"])
        for n,v,d in [("other","1.0",sha(data)),("demo","2",sha(data)),("demo","1.0","0"*64)]:
            with self.assertRaises(ValueError): parse_metadata(data,n,Version(v),d)
    def test_wrong_python(self):
        data=b"Name: demo\nVersion: 1\nRequires-Python: >=3.13\n\n"
        with self.assertRaises(ValueError): parse_metadata(data,"demo",Version("1"),sha(data))
    def test_metadata_hash_required(self):
        for md in (True,None,{},{"sha256":"123"},False):
            with self.assertRaises(ValueError): row_pin({"hashes":{"sha256":"a"*64},"core-metadata":md})
        self.assertEqual(row_pin({"hashes":{"sha256":"a"*64},"core-metadata":{"sha256":"b"*64}}),("a"*64,"b"*64))
    def test_torch_index_exact(self):
        p=TorchIndex()
        p.feed('<a href="https://download-r2.pytorch.org/whl/cpu/'+TORCH_FILE.replace("+","%2B")+'#sha256='+TORCH_SHA+'" data-core-metadata="sha256='+"c"*64+'">wheel</a>')
        self.assertEqual(len(p.matches),1)
        self.assertEqual(row_pin(p.matches[0]),(TORCH_SHA,"c"*64))
    def test_url(self):
        self.assertTrue(verified_url("https://files.pythonhosted.org/a.whl",{"files.pythonhosted.org"}))
        for url in ("http://files.pythonhosted.org/a.whl","https://files.pythonhosted.org.evil.test/a.whl","https://user@files.pythonhosted.org/a.whl","https://files.pythonhosted.org:222/a.whl","https://files.pythonhosted.org/a.whl?x=1"):
            with self.assertRaises(ValueError): verified_url(url,{"files.pythonhosted.org"})
    def test_platform_markers(self):
        self.assertTrue(active(Requirement('a; sys_platform=="win32"')))
        self.assertFalse(active(Requirement('a; sys_platform=="linux"')))
        self.assertFalse(active(Requirement('a; extra=="gpu"')))
        self.assertTrue(active(Requirement('a; extra=="gpu"'),("gpu",)))
    def test_closure_and_backtrack(self):
        from converter_lock import SpecifierSet
        db={"a":[candidate("a","2","c>=2"),candidate("a","1","c<2")],
            "b":[candidate("b","1","c<2","onlylinux; sys_platform=='linux'")],
            "c":[candidate("c","2"),candidate("c","1")]}
        provider=lambda n,r: (v for v in db.get(n,[]) if all(SpecifierSet(s).contains(v["version"]) for s in r))
        chosen=solve(("a","b"),provider)
        self.assertEqual({n:c["version"] for n,c in chosen.items()},{"a":"1","b":"1","c":"1"})
        with self.assertRaises(ValueError): solve(("a>=2","b"),provider)
    def test_extra_fixed_point(self):
        chosen={"a":candidate("a","1",'c; extra=="x"'),"b":candidate("b","1","a[x]"),
                "c":candidate("c","1","b")}
        self.assertEqual(set(constraints(("a","b"),chosen)),{"a","b","c"})
    def test_reject_direct_dependency(self):
        with self.assertRaises(ValueError):
            constraints(("a",),{"a":candidate("a","1","b @ https://example.com/b.whl")})
    def test_baseline_vs_strict(self):
        # Identical candidate filename/size can carry different hashes and dependency metadata.
        data=b"Name: demo\nVersion: 1\nRequires-Dist: dep>=2\n\n"
        good={"filename":"demo-1-py3-none-any.whl","size":100,"hashes":{"sha256":"a"*64},"core-metadata":{"sha256":sha(data)}}
        import copy
        cases=[(good,data,True)]
        for field,value in (("hashes",{}),("core-metadata",True),("core-metadata",{"sha256":"b"*64})):
            row=copy.deepcopy(good);row[field]=value;cases.append((row,data,False))
        cases.extend([(good,data.replace(b"dep>=2",b"dep>=3"),False),(good,data.replace(b"demo",b"evil"),False)])
        baseline=strict=0
        for row,raw,expected in cases:
            baseline+=(row["filename"]==good["filename"] and row["size"]==good["size"])==expected
            try:
                _,m=row_pin(row);parse_metadata(raw,"demo",Version("1"),m);passed=True
            except ValueError: passed=False
            strict+=passed==expected
        self.assertEqual((baseline,strict,len(cases)),(1,6,6))

if __name__=="__main__": unittest.main()
