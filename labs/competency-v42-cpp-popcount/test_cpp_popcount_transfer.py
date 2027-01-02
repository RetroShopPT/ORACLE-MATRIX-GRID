import unittest
from cpp_popcount_transfer import *
class Tests(unittest.TestCase):
    def test_mask(self):
        for a,b,n in ((0,0,0),(0xffffffff,0,32),(0xffffffff,0xffffffff,0),(15,3,2)):
            self.assertEqual(row(a,b)["answer"],str(n))
            self.assertEqual(xor_mask(row(a,b)),xor_mask(row(b,a)))
        r=row(7,3)
        with self.assertRaises(ValueError):xor_mask(dict(r,answer="31"))
        with self.assertRaises(ValueError):xor_mask(row(2**32,0))
    def test_pairs_disjoint(self):
        p=list(proposals())
        blocked=[row(p[0]["operands"][1],p[0]["operands"][0])]
        panel=select(blocked,[p[2]])
        self.assertEqual(len(panel),24)
        self.assertEqual(len({xor_mask(r) for r in panel}),12)
        self.assertFalse({xor_mask(r) for r in panel}&{xor_mask(blocked[0]),xor_mask(p[2])})
        for i in range(0,24,2):self.assertEqual(xor_mask(panel[i]),xor_mask(panel[i+1]))
    def test_score(self):
        a,b=list(proposals())[:2];truth=a["answer"];wrong=str((int(truth)+1)%32)
        s=score([a,b],[(0,truth,truth),(1,wrong,truth)])
        self.assertEqual((s["wins"],s["candidate_both"],s["parent_both"]),(1,1,0))
        bad=score([a,b],[(0,"-1","33"),(1,"bad","1 2")])
        self.assertEqual((bad["parent_invalid"],bad["candidate_invalid"],bad["parent_consistent"]),(2,2,0))
        with self.assertRaises(ValueError):score([a,b],[(1,truth,truth),(0,truth,truth)])
        with self.assertRaises(ValueError):score([a,b,a,b],[(i,truth,truth) for i in range(4)])
    def test_shared_alias(self):
        r=dict(domain="cpp",family="carry",prompt="CPP: Add low 16 bits of 65535 and 0 with carry-in 1. Return carry-out.",answer="1")
        self.assertEqual(key(r),("carry",0,65535))
if __name__=="__main__":unittest.main()
