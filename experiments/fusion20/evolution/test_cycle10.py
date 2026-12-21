import json,tempfile,unittest,hashlib
from pathlib import Path
from cycle10 import choose,slot,priority,observed_keys
class Test(unittest.TestCase):
    def test_slot(self):
        self.assertEqual(slot(299),0)
        self.assertEqual(slot(300),1)
        self.assertEqual(slot(599),1)
        self.assertEqual(slot(600),2)
    def test_newest_and_seen(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            p=root/"report.json"
            p.write_text(json.dumps(dict(evaluation_scope="v44_m68k",accepted_experimental=True)))
            key=hashlib.sha256(p.read_bytes()).hexdigest()
            self.assertEqual(choose([p],set())[2],key)
            self.assertIsNone(choose([p],{key}))
            (root/"cycle10-1.json").write_text(json.dumps(dict(status="audited",candidate_hash=key)))
            (root/"cycle10-2.json").write_text(json.dumps(dict(status="deferred",candidate_hash="not-done")))
            self.assertEqual(observed_keys(root),{key})
    def test_rejected_not_selected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"report.json"
            p.write_text(json.dumps(dict(evaluation_scope="v44_m68k",accepted_experimental=False)))
            self.assertIsNone(choose([p],set()))
    def test_priority(self):
        m={"a":dict(projected_hits=0,exact_hits=0,source_recognized=80,source_rows=80,target_recognized=10,target_rows=10)}
        self.assertIn("holdout",priority({},m))
        self.assertIn("lineage",priority({"prior_experimental":True},m))
        m["a"]["target_recognized"]=9
        self.assertIn("overlap",priority({},m))
        m["a"]["target_recognized"]=10
        m["a"]["projected_hits"]=1
        self.assertIn("overlap",priority({},m))
if __name__=="__main__":unittest.main()
