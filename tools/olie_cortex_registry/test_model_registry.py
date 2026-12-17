import sqlite3,tempfile,unittest
from pathlib import Path
import model_registry as m
class Tests(unittest.TestCase):
 def fixture(self):
  return {"id":m.BASE,"status":"limited_diagnostic_observed","diagnostic_total":2,"diagnostic_passed":2}
 def test_exact(self):self.assertEqual(m.route([],False,False,"exact","private")["route"],"deterministic_local")
 def test_private_blocked(self):self.assertEqual(m.route([self.fixture()],False,True,"code","private")["route"],"defer_local")
 def test_public_no_transfer(self):
  r=m.route([],False,False,"research","public");self.assertFalse(r["automatic_external_transfer"]);self.assertFalse(r["automatic_spend"])
 def test_base_review(self):
  r=m.route([self.fixture()],True,True,"code","private");self.assertEqual(r["model"],m.BASE);self.assertFalse(r["execution_started"])
 def test_reject_candidate(self):
  r=self.fixture();r["id"]="Qwen3-0.6B-4bit";self.assertIsNone(m.route([r],True,True,"code","private")["model"])
 def test_reject_regression(self):
  r=self.fixture();r["diagnostic_passed"]=1;self.assertIsNone(m.route([r],True,True,"code","private")["model"])
 def test_empty(self):
  with tempfile.TemporaryDirectory() as d:self.assertTrue(all(x["status"]=="not_admitted" for x in m.inspect(Path(d),{})))
 def test_unknown_class(self):
  with self.assertRaises(ValueError):m.route([],False,False,"code","unknown")
 def test_index_freshness(self):
  with tempfile.TemporaryDirectory() as d:
   path=Path(d)/"db";conn=sqlite3.connect(path)
   conn.execute("CREATE TABLE index_runs(project,commit_id)")
   conn.executemany("INSERT INTO index_runs VALUES(?,?)",[("a","a"*40),("b","b"*40),("c","c"*40)]);conn.commit();conn.close()
   self.assertEqual(m.rag_freshness(path,lambda p:{"a":"a"*40,"b":"a"*40}.get(p)),{"current_projects":1,"stale_projects":1,"unverified_projects":1})
 def test_supervisor_plan(self):
  model={"status":"verified_download_pending_evaluation"}
  a=m.next_actions({"indexed_projects":3,"semantic_projects":1,"stale_projects":0},{"job_observations":3},[model],False,True)
  self.assertEqual([x["status"] for x in a],["blocked_resource_gate","blocked_resource_gate","insufficient_data"])
if __name__=="__main__":unittest.main()
