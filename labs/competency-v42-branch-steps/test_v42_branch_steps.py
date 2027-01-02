import unittest
from v42_branch_steps import *

class BranchTests(unittest.TestCase):
    def test_bounds(self):
        for pc, byte, expected in ((0,255,16777215),(0,128,16777088),(16777215,1,0),(16777215,127,126),(45,0,45)):
            self.assertEqual(exact(pc,byte),expected)
        for pc,b in ((-1,2),(0,-1),(0,256),(True,1),(MASK+1,0)):
            with self.assertRaises(ValueError): exact(pc,b)
    def test_disjoint(self):
        rows=list(proposals())
        alias=dict(rows[0],prompt=rows[0]["prompt"].replace("M68K:", "ARM64:").replace(str(rows[0]["raw"]) + ".",str(rows[0]["raw"]+256)+"."))
        self.assertEqual(key(alias),key(rows[0]))
        panel=select([alias],[rows[2]],[rows[4]],pairs=12)
        self.assertEqual(len(panel),24)
        self.assertFalse(set(map(key,panel)) & set(map(key,[alias,rows[2],rows[4]])))
        for i in range(0,24,2):
            self.assertEqual(panel[i]["pc"], panel[i+1]["pc"])
            self.assertLess(key(panel[i])[1],128); self.assertGreaterEqual(key(panel[i+1])[1],128)
    def test_wrong(self):
        r=list(proposals())[0]
        with self.assertRaises(ValueError):key(dict(r,answer="0"))
        for bad in (None,"1+1","-1","256","1 2","１２３"):
            self.assertIsNone(parse(bad,255))
        self.assertEqual(parse(" 255 ",255),255)
    def test_diagnostics(self):
        r=list(proposals())[:2]
        pc,b0=key(r[0]); _,b1=key(r[1])
        out=score(r,[(0,str(pc),str(b0)),(1,r[1]["answer"],str(b1-128))])
        self.assertEqual(out["groups"]["all"]["wins"],1)
        self.assertEqual(out["groups"]["all"]["losses"],1)
        self.assertEqual(out["first_divergence"],{"correct":1,"sign":1})
        with self.assertRaises(ValueError):score(r,[(1,"0","0"),(0,"0","0")])
        with self.assertRaises(ValueError):score(r,[(0,"0","0")])
        with self.assertRaises(ValueError):score([r[0],r[0]],[(0,"0","0"),(1,"0","0")])
if __name__ == "__main__":unittest.main()
