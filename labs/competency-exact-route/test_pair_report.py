import unittest
from pair_report import compare

K=((0,"decimal"),(0,"hex"))
def native(exact=True,ms=10,status=200,route="completed"):
    return dict(exact=exact,ms=ms,status=status,finish="stop",native_router={"status":route})
def opt(exact=True,ms=1,status=200,finish="stop"):
    return dict(exact=exact,ms=ms,status=status,finish=finish)
class Tests(unittest.TestCase):
    def test_complete(self):
        r=compare(K,[(K[0],native(False)),(K[1],native())],[(K[0],opt()),(K[1],opt())])
        self.assertEqual((r["status"],r["gains"],r["regressions"],r["p50_ratio"]),("complete",1,0,10))
    def test_partial(self):
        r=compare(K,[(K[0],native())],[(K[0],opt())])
        self.assertEqual((r["status"],r["native"]["n"],r["p50_ratio"]),("incomplete",1,None))
    def test_empty(self):
        r=compare(K,[],[])
        self.assertIsNone(r["native"]["p95_ms"]);self.assertEqual(r["status"],"incomplete")
    def test_fallback_http_200(self):
        r=compare(K,[(K[0],native(route="deferred")),(K[1],native())],[(K[0],opt()),(K[1],opt())])
        self.assertEqual((r["status"],r["native"]["n"],len(r["failed"])),("incomplete",1,1))
    def test_reject_duplicate_and_unplanned(self):
        for rows in ([(K[0],native()),(K[0],native())],[((9,"hex"),native())]):
            with self.assertRaises(ValueError):compare(K,rows,[])
    def test_candidate_orphan(self):
        with self.assertRaises(ValueError):compare(K,[],[(K[0],opt())])
    def test_bad_values(self):
        for ms in (float("nan"),float("inf"),0,-1,True):
            with self.assertRaises(ValueError):compare(K,[(K[0],native(ms=ms))],[])
    def test_failed_response(self):
        for item in (opt(status=503),opt(finish="length")):
            r=compare(K,[(K[0],native())],[(K[0],item)])
            self.assertEqual(r["native"]["n"],0)
    def test_accuracy_regression(self):
        r=compare(K,[(K[0],native()),(K[1],native())],[(K[0],opt(False)),(K[1],opt())])
        self.assertEqual((r["regressions"],r["gains"]), (1,0))
if __name__=="__main__":unittest.main()
