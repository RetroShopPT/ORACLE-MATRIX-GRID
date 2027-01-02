import unittest
from and_word_trace import *
class Checks(unittest.TestCase):
    def test_examples(self):
        x,y=0xdeadab56,0x511f
        t=steps(x,y)
        self.assertEqual(t["result"],0x0116)
        self.assertEqual(steps(0xffffffff,0xffff)["result"],65535)
        self.assertEqual(steps(0xffff0000,0xffff)["result"],0)
    def test_early_divergence(self):
        x,y=0x1234ab56,0x511f
        t=steps(x,y);t["d0_low"]^=1
        self.assertTrue(final_only(x,y,t));self.assertEqual(verify(x,y,t),"d0_low")
        t["and_high"]^=1;self.assertEqual(verify(x,y,t),"d0_low")
    def test_strict(self):
        t=steps(1,2);t["d0_low"]=True
        self.assertEqual(verify(1,2,t),"d0_low")
        self.assertEqual(verify(1,2,{"result":0}),"shape")
        for a,b in ((-1,2),(2**32,0),(True,0)):
            with self.assertRaises(ValueError):steps(a,b)
    def test_panel(self):
        a=panel(set(),42);blocked={pair_key(r["d0"],r["d1"]) for r in a}
        b=panel(blocked,42)
        self.assertEqual(len(a),24);self.assertEqual(len(blocked),12)
        self.assertFalse(blocked & {pair_key(r["d0"],r["d1"]) for r in b})
        for i in range(0,len(a),2):
            x,y=a[i:i+2]
            self.assertEqual(pair_key(x["d0"],x["d1"]),pair_key(y["d0"],y["d1"]))
            self.assertNotEqual(x["d0"]>>16,y["d0"]>>16)
            self.assertEqual(steps(x["d0"],x["d1"])["result"],steps(y["d0"],y["d1"])["result"])
    def test_mutations(self):
        c=benchmark(panel(set(),42))
        self.assertEqual(c["cases"],c["candidate_correct"])
        self.assertEqual(c["baseline_false_accept"],24*8)
        self.assertEqual(c["candidate_false_accept"],0)
        self.assertEqual(c["candidate_false_reject"],0)
    def test_classify(self):
        x,y=0x1234ab56,0x511f
        for v,k in ((x&65535,"copy_d0"),(y,"copy_d1"),((x|y)&65535,"or"),((x^y)&65535,"xor")):
            self.assertEqual(classify(x,y,v),k)
if __name__=="__main__":unittest.main()
