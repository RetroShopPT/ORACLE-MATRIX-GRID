import unittest
from resumable_overlap import Snapshot,encode,digest,decode
from overlap_journal import verify_journal
from bench_numeric_overlap import fixtures

def fixture():
    c,rows,_=fixtures()
    src=b"".join(encode(r)+b"\n" for r in rows)
    s=Snapshot(src,0,"a"*64,c)
    chunks=[];p=None;tip=None
    for _ in range(3):
        q=s.advance(p,tip=tip,max_lines=40);p=encode(q);tip=digest(p);chunks.append(p)
    return s,chunks,tip

def baseline(s,rs,tip):
    # Previous restore only sees the final checkpoint and externally pinned tip.
    s._restore(rs[-1],tip)
    return True

class JournalTest(unittest.TestCase):
    def test_baseline_accepts_missing_prefix(self):
        s,rs,tip=fixture()
        self.assertTrue(baseline(s,rs[-1:],tip))
        with self.assertRaisesRegex(ValueError,"predecessor"):verify_journal(s,rs[-1:],tip)
    def test_valid(self):
        s,rs,tip=fixture();q=verify_journal(s,rs,tip)
        self.assertEqual(q["rows"],60);self.assertEqual(q["next_line"],120)
        self.assertFalse(q["complete"]);self.assertFalse(q["clearance"])
    def test_missing_reordered_duplicate_corrupt(self):
        s,rs,tip=fixture()
        for bad in ([rs[0],rs[2]],[rs[1],rs[0],rs[2]],[rs[0],rs[0],rs[1],rs[2]],[rs[0]+b" ",rs[1],rs[2]]):
            self.assertTrue(baseline(s,bad,tip))
            with self.assertRaises(ValueError):verify_journal(s,bad,tip)
    def test_false_row_count(self):
        s,rs,_=fixture();q=decode(rs[-1]);q["rows"]-=1;z=encode(q);b=rs[:-1]+[z]
        self.assertTrue(baseline(s,b,digest(z)))
        with self.assertRaisesRegex(ValueError,"row count"):verify_journal(s,b,digest(z))
    def test_match_regression(self):
        s,rs,_=fixture();before=decode(rs[-2]);q=decode(rs[-1])
        self.assertTrue(before["exact"] or before["numeric"])
        k="exact" if before["exact"] else "numeric";q[k]=[]
        z=encode(q);b=rs[:-1]+[z]
        self.assertTrue(baseline(s,b,digest(z)))
        with self.assertRaisesRegex(ValueError,"match regression"):verify_journal(s,b,digest(z))
    def test_wrong_tip_scope(self):
        s,rs,tip=fixture()
        with self.assertRaises(ValueError):verify_journal(s,rs,"f"*64)
        ss=Snapshot(b"",0,"a"*64,s.candidates)
        with self.assertRaises(ValueError):verify_journal(ss,rs,tip)
    def test_complete_empty_blank(self):
        c=fixture()[0].candidates
        for raw in (b"",b"\n\r\n"):
            s=Snapshot(raw,0,"a"*64,c);p=encode(s.advance())
            self.assertTrue(verify_journal(s,[p],digest(p))["complete"])
            with self.assertRaises(ValueError):verify_journal(s,[p,p],digest(p))
    def test_guard_interrupts_without_mutation(self):
        s,rs,tip=fixture();before=rs[:];n=0
        def guard():
            nonlocal n
            n+=1
            if n==3:raise RuntimeError("pause")
        with self.assertRaises(RuntimeError):verify_journal(s,rs,tip,guard=guard)
        self.assertEqual(rs,before);self.assertEqual(verify_journal(s,rs,tip)["rows"],60)
if __name__=="__main__":unittest.main()
