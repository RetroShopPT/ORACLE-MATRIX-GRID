import unittest,random
from resumable_overlap import Snapshot,encode,digest,decode
from overlap_journal import verify_journal
from incremental_journal import IncrementalJournal
from test_overlap_journal import fixture

def compare(s,rs):
    verifier=IncrementalJournal(s)
    for i,r in enumerate(rs):
        assert verifier.append(r,digest(r))==verify_journal(s,rs[:i+1],digest(r))
    return verifier

class IncrementalTest(unittest.TestCase):
    def test_prefixes(self):
        s,rs,_=fixture();v=compare(s,rs);self.assertEqual(v.tip,digest(rs[-1]))
    def test_resume_replay(self):
        s,rs,_=fixture()
        v=compare(s,rs[:2]);w=compare(s,rs[:2])
        self.assertEqual(v.append(rs[2],digest(rs[2])),w.append(rs[2],digest(rs[2])))
    def test_bad_predecessor_and_duplicate(self):
        s,rs,_=fixture();v=IncrementalJournal(s)
        for r in (rs[1],rs[2]):
            with self.assertRaises(ValueError):v.append(r,digest(r))
        v.append(rs[0],digest(rs[0]))
        before=v.summary()
        for r in (rs[0],rs[2]):
            with self.assertRaises(ValueError):v.append(r,digest(r))
        self.assertEqual(v.summary(),before)
        v.append(rs[1],digest(rs[1]))
    def test_corrupt_tip(self):
        s,rs,_=fixture();v=compare(s,rs[:1]);before=v.summary()
        with self.assertRaises(ValueError):v.append(rs[1]+b" ",digest(rs[1]))
        self.assertEqual(before,v.summary())
    def test_malformed_fields(self):
        s,rs,_=fixture();v=compare(s,rs[:2]);before=v.summary()
        q=decode(rs[2])
        for kw in (dict(rows=q["rows"]-1),dict(next_line=0),dict(clearance=True),dict(complete=True),
                   dict(source_id=True),dict(candidate_sha256="b"*64),dict(exact=["unknown"]),dict(rows=True)):
            z=encode(dict(q,**kw))
            with self.subTest(kw=kw),self.assertRaises(ValueError):v.append(z,digest(z))
            self.assertEqual(before,v.summary())
    def test_monotonic(self):
        s,rs,_=fixture();v=compare(s,rs[:2]);q=decode(rs[2]);before=decode(rs[1])
        k="exact" if before["exact"] else "numeric";self.assertTrue(before[k])
        z=encode(dict(q,**{k:[]}))
        with self.assertRaises(ValueError):v.append(z,digest(z))
    def test_guard_atomic(self):
        s,rs,_=fixture();v=compare(s,rs[:1]);before=v.summary();tip=v.tip
        def guard():raise RuntimeError("pause")
        with self.assertRaises(RuntimeError):v.append(rs[1],digest(rs[1]),guard=guard)
        n=0
        def late():
            nonlocal n
            n+=1
            if n==3:raise RuntimeError("pause")
        with self.assertRaises(RuntimeError):v.append(rs[1],digest(rs[1]),guard=late)
        self.assertEqual((before,tip),(v.summary(),v.tip))
        v.append(rs[1],digest(rs[1]))
    def test_empty_and_blank(self):
        for raw in (b"",b"\n\r\n"):
            s=Snapshot(raw,0,"a"*64,fixture()[0].candidates);r=encode(s.advance())
            v=compare(s,[r]);self.assertTrue(v.summary()["complete"])
            with self.assertRaises(ValueError):v.append(r,digest(r))
    def test_varied_journals(self):
        rng=random.Random(137);c=fixture()[0].candidates
        for n in (1,17,100,1000):
            raw=b"".join((b"\n" if rng.randrange(3)==0 else encode({"text":"1 2"})) for _ in range(n))
            s=Snapshot(raw,1,"b"*64,c);rs=[];p=tip=None
            while True:
                q=s.advance(p,tip=tip,max_lines=rng.randrange(1,63));p=encode(q);tip=digest(p);rs.append(p)
                if q["complete"]:break
            self.assertTrue(compare(s,rs).summary()["complete"])
if __name__=="__main__":unittest.main()
