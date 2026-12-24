import unittest,copy
from compare_direct import digest,qualify,compare
from move_byte import solve
class TestComparison(unittest.TestCase):
    def setUp(self):
        rows=[[0x12345600+i*256,0xdeadbe00+i,i] for i in range(16)]
        reg=[{"prompt":f"synthetic {i}"} for i in range(4)]
        self.f=dict(rows=rows,expected=[list(solve(*r)) for r in rows],regression=reg,sha256=digest(rows),regression_sha256=digest(reg),admitted=False,overlap=0)
        self.b=dict(holdout_sha256=self.f["sha256"],regression_sha256=self.f["regression_sha256"],status="evaluated",training=False,max_new_tokens=24,direct={"total":16,"full":0},regression={"total":4,"actual":1})
    def test_baseline(self):qualify(self.f,self.b)
    def test_tamper(self):
        for key,value in (("admitted",True),("overlap",1),("sha256","bad"),("regression_sha256","bad"),("expected",[])):
            f=copy.deepcopy(self.f);f[key]=value
            with self.assertRaises(ValueError):qualify(f,self.b)
    def test_bad_baseline(self):
        for k,v in (("holdout_sha256","bad"),("regression_sha256","bad"),("status","deferred"),("training",True),("max_new_tokens",25),("direct",{"total":16,"full":1})):
            b=copy.deepcopy(self.b);b[k]=v
            with self.assertRaises(ValueError):qualify(self.f,b)
    def test_no_lost_cases(self):
        for reg,proved in ((0,False),(1,False),(2,False),(4,True)):
            c=compare(self.b,{"full":5},reg)
            self.assertEqual((c["gains"],c["regressions"]),(5,0))
            self.assertEqual(c["regression_no_lost_cases_proven"],proved)
            self.assertEqual(c["regression_aggregate_not_worse"],reg>=1)
    def test_not_weights(self):self.assertFalse(compare(self.b,{"full":1},4)["model_weights_changed"])
if __name__=="__main__":unittest.main()
