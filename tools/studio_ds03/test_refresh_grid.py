import unittest
from refresh_grid import sanitize, BOOLS
class GridTests(unittest.TestCase):
 def fixture(self):
  return {"schema":"matrix-grid.host-doctor.v1","status":"staged_not_enrolled","peer_count":2,"free_gib":35.1,**{k:False for k in BOOLS},"ip":"do not export","key":"do not export"}
 def test_allowlist(self):
  result=sanitize(self.fixture());self.assertNotIn("ip",result);self.assertNotIn("key",result);self.assertEqual(result["peer_count"],2);self.assertFalse(result["enrollment_performed"])
 def test_false_claim(self):
  d=self.fixture();d["remote_jobs_started"]=True
  with self.assertRaises(ValueError):sanitize(d)
 def test_invalid_metric(self):
  d=self.fixture();d["free_gib"]=float("nan")
  with self.assertRaises(ValueError):sanitize(d)
 def test_missing(self):
  d=self.fixture();del d["storage_gate"]
  with self.assertRaises(ValueError):sanitize(d)
if __name__=="__main__":unittest.main()
