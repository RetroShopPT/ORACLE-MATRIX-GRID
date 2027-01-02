import unittest
from v45_subtract_transfer import *

class Tests(unittest.TestCase):
    def test_exact(self):
        for x,y,z in [(0,1,MASK),(1,0,1),(MASK,MASK,0),(0x7fffffff,MASK,0x80000000)]:
            self.assertEqual(exact(x,y),z)
        for x in (-1,1<<32,True):
            with self.assertRaises(ValueError):exact(x,1)
    def test_invariant(self):
        for a,b in zip(list(proposals())[::2],list(proposals())[1::2]):
            self.assertEqual(key(a),key(b))
            self.assertEqual((int(a["answer"])+int(b["answer"]))&MASK,0)
        with self.assertRaises(ValueError):key(dict(row(1,2),answer="1"))
        with self.assertRaises(ValueError):key(dict(row(1,2),operands=[2,1]))
        with self.assertRaises(ValueError):key(dict(row(1,2),operands=[True,2]))
    def test_exclusion(self):
        pool=list(proposals());panel=select([pool[1]],[pool[2]])
        self.assertEqual(len(panel),24)
        self.assertFalse({key(pool[0]),key(pool[3])}&{key(r) for r in panel})
        self.assertEqual(len({key(r) for r in panel}),12)
    def test_score(self):
        p=list(proposals())[:2]
        s=score(p,[(0,p[0]["answer"],"0"),(1,p[1]["answer"],"0")])
        self.assertEqual((s["parent_both"],s["candidate_both"],s["candidate_inverse"],s["losses"]),(1,0,1,2))
        bad=score(p,[(0,"-1","4294967296"),(1,"bad","1 2")])
        self.assertEqual((bad["parent_invalid"],bad["candidate_invalid"]),(2,2))
        with self.assertRaises(ValueError):score(p,[(1,"0","0"),(0,"0","0")])
        with self.assertRaises(ValueError):score(p+p,[(i,"0","0") for i in range(4)])
if __name__=="__main__":unittest.main()
