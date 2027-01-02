"""Synthetic evidence only: never the frozen operands or model outputs."""
import unittest
from copy import deepcopy
from resume_evidence import verify

def meta():
    return dict(holdout_sha256="a"*64,gateway_sha256="b"*64,subset_indices=[0,5,11],
                training=False,promoted=False,production_changed=False)
def native(i,exact=False,status=200,router="completed"):
    return dict(i=i,exact=exact,status=status,finish="stop",ms=1000,
                native_router=dict(status=router,model="synthetic") if router else None)
def candidate(i):
    return dict(i=i,exact=True,status=200,finish="stop",ms=2)
class ResumeTests(unittest.TestCase):
    def setUp(self):
        self.prior=dict(meta(),candidate_json=dict(n=12,exact=12))
        self.n=[native(i) for i in [0,5,11]]
        self.c=[candidate(i) for i in [0,5,11]]
        self.current=dict(meta(),native_route_complete=True,baseline_rows=self.n)
    def verifier(self):return verify(self.prior,self.current,self.n,self.c)
    def test_complete(self):
        r=self.verifier()
        self.assertEqual(r["matched"],[0,5,11]);self.assertEqual(r["candidate"]["exact"],3)
        self.assertEqual(r["baseline"]["exact"],0);self.assertEqual(r["p50_ratio"],500)
    def test_deferred_no_model_errors(self):
        self.n=[];self.c=[];self.current.update(native_route_complete=False,baseline_rows=self.n)
        r=self.verifier();self.assertEqual(r["baseline"]["n"],0)
        self.assertEqual(r["unattempted"],[0,5,11]);self.assertIsNone(r["p50_ratio"])
    def test_partial(self):
        self.n=[native(0,True),native(5,status=503,router=None)];self.c=[candidate(0)]
        self.current.update(native_route_complete=False,baseline_rows=self.n)
        r=self.verifier();self.assertEqual(r["matched"],[0]);self.assertEqual(r["baseline"]["exact"],1)
        self.assertEqual(r["incomplete"],[5]);self.assertEqual(r["unattempted"],[11])
    def test_hash_and_subset(self):
        for key,bad in (("holdout_sha256","c"*64),("gateway_sha256","c"*64),("subset_indices",[0,1,2])):
            before=self.current[key];self.current[key]=bad
            with self.assertRaises(ValueError):self.verifier()
            self.current[key]=before
    def test_no_repeat(self):
        self.prior["baseline_rows"]=[native(0)]
        with self.assertRaises(ValueError):self.verifier()
    def test_unsafe_execution(self):
        for key in ("training","promoted","production_changed"):
            self.current[key]=True
            with self.assertRaises(ValueError):self.verifier()
            self.current[key]=False
    def test_mismatched_journal(self):
        self.n=deepcopy(self.n);self.n[0]["ms"]=5
        with self.assertRaises(ValueError):self.verifier()
    def test_false_completion(self):
        self.current["native_route_complete"]=False
        with self.assertRaises(ValueError):self.verifier()
    def test_wrong_candidate(self):
        self.c[0]["exact"]=False
        with self.assertRaises(ValueError):self.verifier()
    def test_candidate_without_baseline(self):
        self.n=self.n[1:];self.current["baseline_rows"]=self.n
        with self.assertRaises(ValueError):self.verifier()
    def test_duplicate(self):
        self.c.append(candidate(0))
        with self.assertRaises(ValueError):self.verifier()
if __name__=="__main__":unittest.main()
