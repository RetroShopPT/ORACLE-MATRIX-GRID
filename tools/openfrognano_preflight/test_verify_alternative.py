import unittest
from pip._vendor.packaging.tags import Tag
from verify_alternative import verify_graph,direct_root_deviations,paired
from converter_lock import ENV,parse_wheel_filename

TAG={Tag("py3","none","any")}
def row(n,v="1",*deps):
    return dict(name=n,version=v,filename=f"{n}-{v}-py3-none-any.whl",
        requires_dist=list(deps),url=f"https://files.pythonhosted.org/{n}-{v}-py3-none-any.whl",
        sha256="a"*64,metadata_sha256="b"*64)

class VerifyAlternativeTests(unittest.TestCase):
    def test_graph_extras_fixed_point_and_marker(self):
        rows=[row("a","1","b[foo]","d; sys_platform == 'linux'"),
              row("b","1","c; extra == 'foo'"),row("c","1","a")]
        r=verify_graph(("a",),rows,TAG,ENV,ENV)
        self.assertEqual(r["wheels"],3)
        self.assertEqual(r["expanded_extra_contexts"],1)
        self.assertEqual(r["marker_mismatches"],0)
        self.assertEqual(r["marker_decisions_checked"],3)
    def test_reject_missing_or_unreachable(self):
        for rows in ([row("a","1","b")],[row("a"),row("b")],[row("a"),row("a")],
                     [row("a","1","b>=2"),row("b")],
                     [row("a","1","b @ https://example.invalid/b"),row("b")]):
            with self.assertRaises(ValueError): verify_graph(("a",),rows,TAG,ENV,ENV)
    def test_marker_mismatch(self):
        rows=[row("a","1","b; sys_platform=='win32'"),row("b")]
        with self.assertRaises(ValueError):
            verify_graph(("a",),rows,TAG,dict(ENV,sys_platform="linux"),ENV)
    def test_root_deviations(self):
        self.assertEqual(direct_root_deviations(("a==1","b<2","c"),[row("a","2"),row("b")]),["a==1","c"])
        self.assertEqual(direct_root_deviations(("a>=1",),[row("a","2")]),[])
    def test_wheel_identity(self):
        r=row("a")
        for bad in (dict(r,name="b"),dict(r,version="2"),dict(r,filename="a-1-cp312-cp312-win_amd64.whl")):
            with self.assertRaises(ValueError):verify_graph(("a",),[bad],TAG,ENV,ENV)
    def test_paired_snapshot_dedup(self):
        old=[row("a"),row("b")]
        new=[row("a"),row("b","2")]
        def one_call(coords):
            self.assertEqual(coords,[("a","1"),("b","1"),("b","2")])
            return {k:(["GHSA-test"] if k==("b","1") else []) for k in coords},"c"*64
        resolver_tag=parse_wheel_filename(old[0]["filename"])[3]
        r=paired(old,new,resolver_tag,one_call)
        self.assertEqual(r["unique_queries"],3)
        self.assertEqual(r["baseline"]["packages_with_advisories"],1)
        self.assertEqual(r["candidate"]["packages_with_advisories"],0)
        with self.assertRaises(ValueError):
            paired(old,new,resolver_tag,lambda c:({c[0]:[]},"c"*64))
if __name__=="__main__":unittest.main()
