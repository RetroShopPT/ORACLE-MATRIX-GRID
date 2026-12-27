import unittest
from overlap_coverage import coverage
from resumable_overlap import Snapshot, encode, digest, decode
from overlap_journal import verify_journal

ENGINE="a"*64
C=[("a","first 1 2",1,2),("b","second 3 4",3,4),("c","third 5 6",5,6)]

def entry(sid, rows, limit=4096, candidates=C, engine=ENGINE):
    source=b"".join(encode(r) for r in rows)
    snap=Snapshot(source,sid,engine,candidates)
    raw=encode(snap.advance(max_lines=limit))
    verify_journal(snap,[raw],digest(raw))
    return sid,digest(source),digest(raw),raw

def change(e,**kw):
    d=decode(e[3]);d.update(kw);r=encode(d)
    return e[:2]+(digest(r),r)

def example():
    return [entry(0,[{"prompt":C[0][1]},{"prompt":C[1][1]}]),
            entry(1,[{"prompt":C[0][1]},{"text":"5 6"}])]

class CoverageTest(unittest.TestCase):
    def test_union(self):
        es=example()
        self.assertEqual(sum(len(set(decode(e[3])["exact"])|set(decode(e[3])["numeric"])) for e in es),4)
        r=coverage(C,ENGINE,es)
        self.assertEqual((r["combined_rejected"],r["exact_rejected"],r["numeric_rejected"]),(3,2,3))
        self.assertEqual((r["rows"],r["complete_sources"],r["partial_sources"]),(4,2,0))
        self.assertIs(r["clearance"],False)
    def test_partial(self):
        es=example()[:1]+[entry(1,[{"text":"5 6"},{"prompt":C[0][1]}],1)]
        r=coverage(C,ENGINE,es)
        self.assertEqual((r["combined_rejected"],r["rows"],r["partial_sources"],r["declared_lines"]),(3,3,1,4))
    def test_alias(self):
        a=example()[0]; b=entry(1,[{"prompt":C[0][1]},{"prompt":C[1][1]}])
        with self.assertRaises(ValueError):coverage(C,ENGINE,[a,b])
    def test_duplicate_id(self):
        a=example()[0];b=entry(0,[{"text":"5 6"}])
        with self.assertRaises(ValueError):coverage(C,ENGINE,[a,b])
    def test_pool_mismatch(self):
        with self.assertRaises(ValueError):coverage(C,ENGINE,[entry(0,[{}],candidates=C[::-1])])
    def test_engine_mismatch(self):
        with self.assertRaises(ValueError):coverage(C,ENGINE,[entry(0,[{}],engine="b"*64)])
    def test_tip(self):
        e=example()[0]
        with self.assertRaises(ValueError):coverage(C,ENGINE,[e[:2]+("f"*64,e[3])])
    def test_flags_and_cursor(self):
        e=example()[0]
        for kw in (dict(clearance=True),dict(complete=False),dict(rows=3),dict(rows=True),dict(next_line=-1),dict(line_count=True)):
            with self.subTest(kw=kw),self.assertRaises(ValueError):coverage(C,ENGINE,[change(e,**kw)])
    def test_unknown_and_duplicate_matches(self):
        e=example()[0]
        for v in (["x"],["a","a"],["b","a"],[True]):
            with self.subTest(v=v),self.assertRaises(ValueError):coverage(C,ENGINE,[change(e,exact=v)])
    def test_source_identity(self):
        e=example()[0]
        for z in (change(e,source_id=True),change(e,source_id=1),change(e,source_sha256="b"*64)):
            with self.assertRaises(ValueError):coverage(C,ENGINE,[z])
    def test_empty_source(self):
        r=coverage(C,ENGINE,[entry(0,[])])
        self.assertEqual((r["rows"],r["complete_sources"],r["combined_rejected"]),(0,1,0))
        self.assertFalse(r["clearance"])
    def test_no_sources(self):
        with self.assertRaises(ValueError):coverage(C,ENGINE,[])
if __name__=="__main__":unittest.main()
