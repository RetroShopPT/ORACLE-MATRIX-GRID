import json
import tempfile
import unittest
from pathlib import Path
from lineage import verify,sha,artifact_hashes,ARTIFACTS

class LineageTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.r=Path(self.temp.name)
        self.p=self.r/"continuous-000001";self.c=self.r/"continuous-000002"
        for path in (self.p,self.c):
            (path/"adapter").mkdir(parents=True)
            for f in ARTIFACTS:(path/"adapter"/f).write_text(path.name+f)
        self.base=dict(evaluation_scope="v44_m68k",domain="m68k",revision="r",model="model",
            accepted_experimental=True,adapter_saved=True,promoted=False,practice_replay_ids=[],
            curriculum_generation=1,bank_sha256="bank")
        self.parent=dict(self.base,prior_experimental=False,lineage=None,continuous_shard=0)
        self.write(self.p,self.parent)
        self.child=dict(self.base,prior_experimental=True,continuous_shard=1,lineage=dict(schema=1,mode="inherited",
            parent=dict(run=self.p.name,report_sha256=sha(self.p/"report.json"),artifacts=artifact_hashes(self.p)),
            artifacts=artifact_hashes(self.c)))
        self.write(self.c,self.child)
        self.previous=dict(candidate=self.p.name,report_sha256=sha(self.p/"report.json"),
            adapter_sha256=artifact_hashes(self.p)["adapter_model.safetensors"],status="evaluated")
    def tearDown(self):self.temp.cleanup()
    def write(self,path,report):(path/"report.json").write_text(json.dumps(report))
    def check(self):return verify(self.r,self.c.name,sha(self.c/"report.json"),"r",self.previous)
    def test_valid(self):
        self.assertEqual(self.check()["parent"],self.p.name)
    def test_modified_child_report(self):
        with self.assertRaises(ValueError):verify(self.r,self.c.name,"0"*64,"r",self.previous)
    def test_parent_tamper(self):
        self.parent["model"]="other";self.write(self.p,self.parent)
        with self.assertRaisesRegex(ValueError,"parent report"):self.check()
    def test_artifact_tamper(self):
        (self.c/"adapter"/ARTIFACTS[1]).write_text("different")
        with self.assertRaisesRegex(ValueError,"artifact mismatch"):self.check()
    def test_wrong_parent(self):
        self.child["lineage"]["parent"]["run"]="../outside";self.write(self.c,self.child)
        with self.assertRaisesRegex(ValueError,"invalid run name"):self.check()
    def test_prior_wrong_evaluation(self):
        self.previous["adapter_sha256"]="wrong"
        with self.assertRaisesRegex(ValueError,"evaluation fingerprint"):self.check()
    def test_shard_reused(self):
        self.child["continuous_shard"]=0;self.write(self.c,self.child)
        with self.assertRaisesRegex(ValueError,"same training shard"):self.check()
    def test_practice_replay(self):
        self.child["practice_replay_ids"]=["practice"];self.write(self.c,self.child)
        with self.assertRaisesRegex(ValueError,"provenance"):self.check()
if __name__=="__main__":unittest.main()
