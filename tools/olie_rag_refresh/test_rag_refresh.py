import sqlite3,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import rag_refresh as r
class Tests(unittest.TestCase):
 def host(self):
  return {"process_observation":True,"build_processes":{},"host":{"free_bytes":35*r.GIB,"load_1m":1,"logical_cores":10,"swap_used_mib":4800,"compilation_gate":{"metrics":{"pressure":"normal"}}}}
 def test_gate(self):
  self.assertTrue(r.gate(self.host(),4800))
  h=self.host();h["build_processes"]={"build":1};self.assertFalse(r.gate(h))
 def test_disk(self):
  h=self.host();h["host"]["free_bytes"]=25*r.GIB;self.assertFalse(r.gate(h))
 def test_pressure(self):
  h=self.host();h["host"]["compilation_gate"]["metrics"]["pressure"]="warning";self.assertFalse(r.gate(h))
 def test_swap_growth(self):self.assertFalse(r.gate(self.host(),4600))
 def test_plan(self):
  d=r.plan({"ORACLE":{"commit":"a"*40}},{"ORACLE":"a"*40,"invalid":"c"*40});self.assertEqual([x["action"] for x in d],["current"])
 def test_backup(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);db=root/"m.sqlite";c=sqlite3.connect(db);c.execute("CREATE TABLE demo(x)");c.execute("INSERT INTO demo VALUES(1)");c.commit();c.close();p=r.backup(db,root/"checkpoints")
   with sqlite3.connect(p) as c:self.assertEqual(c.execute("SELECT x FROM demo").fetchone(),(1,))
   self.assertEqual(p.stat().st_mode&0o777,0o600)
 def test_dedup(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/"h.sqlite";report={"observed_at":"2026-12-17","results":[{"project":"ORACLE","commit":"a"*40,"status":"lexical_current","chunks":5}]}
   self.assertEqual(r.record(p,report),1);self.assertEqual(r.record(p,report),1)
if __name__=="__main__":unittest.main()
