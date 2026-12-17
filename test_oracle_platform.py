import json,tempfile,unittest
from unittest.mock import patch
from pathlib import Path
from oracle_platform import registry,comparable_history,transfer_candidate,candidate_store
class PlatformTests(unittest.TestCase):
    def test_registry(self):
        r=registry();names=[x["name"] for x in r["engines"]]
        self.assertEqual(len(names),18);self.assertEqual(len(set(names)),18)
        self.assertEqual(len(r["advanced"]),14)
        self.assertTrue(all(x["limit"] for x in r["engines"]))
    def test_prediction_insufficient(self):
        self.assertEqual(comparable_history([]),[])
        p={"project":"A","checkout":"/a","repo":"a/b","branch":"main","commit":"a","session":"s"}
        r={"kind":"swift-test","params":json.dumps(p),"status":"succeeded","started":"2026-01-01T00:00:00+00:00","finished":"2026-01-01T00:00:10+00:00"}
        self.assertIsNone(comparable_history([r])[0]["median_success_seconds"])
        self.assertEqual(comparable_history([r]*5)[0]["median_success_seconds"],10)
        p["commit"]="b";r2={**r,"params":json.dumps(p)}
        self.assertEqual(len(comparable_history([r]*4+[r2])),2)
    def test_candidate(self):
        # Simulate an explicitly configured project; public defaults have none.
        with patch("coordination.project",side_effect=lambda name:name):
            c=transfer_candidate("ORACLE","Example Project","Resource check","https://example.invalid/evidence")
        self.assertFalse(c["automatic_application"])
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"db"
            self.assertTrue(candidate_store(c,p)["created"])
            self.assertFalse(candidate_store(c,p)["created"])
        with self.assertRaises(ValueError):transfer_candidate("ORACLE","ORACLE","x","y")
