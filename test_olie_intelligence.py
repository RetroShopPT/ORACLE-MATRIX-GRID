import json,tempfile,unittest
from pathlib import Path
from olie_intelligence import plan_route,model_info,fuse,connect_metrics
class IntelligenceTests(unittest.TestCase):
    def test_local_only(self):
        r=plan_route("generation","local_only",True,False,False,False,False)
        self.assertEqual(r["route"],"defer_or_local_manual");self.assertFalse(r["automatic_external_transfer"])
    def test_generation_gate(self):
        self.assertEqual(plan_route("generation","private",True,False,True,True,True)["route"],"authorized_connector_review")
        self.assertEqual(plan_route("generation","private",True,True,True,True,True)["route"],"local_llm_candidate")
    def test_knowledge(self):
        self.assertEqual(plan_route("knowledge","private",False,False,False,False,True)["route"],"local_lexical")
        self.assertEqual(plan_route("knowledge","private",True,False,False,False,False)["route"],"local_index_required")
    def test_build_gate(self):
        self.assertEqual(plan_route("build","public",True,False,False,False,False)["route"],"defer_heavy_work")
    def test_fusion(self):
        a={"path":"a","commit_id":"sha","excerpt":"first"}
        b={"path":"b","commit_id":"sha","excerpt":"second"}
        out=fuse([a,b],[b]);self.assertEqual(out[0]["path"],"b");self.assertEqual(len(out[0]["methods"]),2)
    def test_invalid_model(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/"config.json").write_text(json.dumps({"auto_map":{"model":"bad"}}))
            self.assertEqual(model_info(p)["status"],"invalid")
    def test_candidate_metadata(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/"config.json").write_text('{"model_type":"test","quantization":{"bits":4}}')
            (p/"model.safetensors").write_bytes(b"synthetic fixture only");(p/"tokenizer.json").write_text("{}")
            self.assertEqual(model_info(p)["status"],"candidate_metadata_only")
            (p/"unsafe.py").write_text("never run");self.assertEqual(model_info(p)["status"],"invalid")
    def test_metric_schema_no_query(self):
        with tempfile.TemporaryDirectory() as d:
            with connect_metrics(Path(d)/"metrics") as db:
                names=[x[1] for x in db.execute("PRAGMA table_info(retrievals)")]
                self.assertNotIn("query",names);self.assertNotIn("prompt",names)
