import unittest
from pair_evidence import qualify

def n(i, **kwargs):
    return dict(dict(i=i, status=200, exact=False, finish="stop", ms=20,
                     native_router={"status":"completed","model":"test-model"}), **kwargs)
def c(i, **kwargs):
    return dict(dict(i=i, status=200, exact=True, finish="stop", ms=2), **kwargs)

class PairEvidence(unittest.TestCase):
    def test_completed(self):
        r=qualify([0,7,15],[n(0),n(7),n(15)],[c(0),c(7),c(15)])
        self.assertTrue(r["complete"]); self.assertEqual(r["baseline"]["exact"],0)
        self.assertEqual(r["candidate"]["exact"],3); self.assertEqual(r["p50_ratio"],10)
    def test_deferred(self):
        r=qualify([0,7,15],[n(0,status=503)],[c(0)])
        self.assertEqual(r["matched"],[]); self.assertEqual(r["incomplete"],[0])
        self.assertEqual(r["baseline"]["n"],0); self.assertIsNone(r["p50_ratio"])
    def test_missing(self):
        r=qualify([0,7,15],[n(0),n(7)],[c(0)])
        self.assertEqual(r["matched"],[0]); self.assertEqual(r["incomplete"],[7])
        self.assertEqual(r["unattempted"],[15]); self.assertFalse(r["complete"])
    def test_router_incomplete(self):
        r=qualify([0],[n(0,native_router={"status":"deferred","model":"x"})],[c(0)])
        self.assertEqual(r["matched"],[])
    def test_wrong_candidate_not_excluded(self):
        r=qualify([0],[n(0,exact=True)],[c(0,exact=False,finish="length")])
        self.assertTrue(r["complete"]); self.assertEqual(r["candidate"]["exact"],0)
        self.assertEqual(r["candidate"]["stop"],0)
    def test_duplicate(self):
        for native,candidate in [([n(0),n(0)],[c(0)]),([n(0)],[c(0),c(0)])]:
            with self.assertRaises(ValueError): qualify([0],native,candidate)
    def test_wrong_index(self):
        with self.assertRaises(ValueError): qualify([0],[n(7)],[c(0)])
    def test_bad_latency(self):
        for t in (float("nan"),float("inf"),-1,True,"2"):
            self.assertEqual(qualify([0],[n(0,ms=t)],[c(0)])["matched"],[])
    def test_empty(self):
        r=qualify([],[],[]);self.assertFalse(r["complete"]);self.assertIsNone(r["p50_ratio"])
    def test_index_validation(self):
        for indices in ([0,0],[True],[-1]):
            with self.assertRaises(ValueError): qualify(indices,[],[])
if __name__=="__main__":unittest.main()
