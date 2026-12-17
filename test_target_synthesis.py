import io,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch,Mock
from target_curriculum import LANGS,normalize,curriculum,expected,semantic_pass
from target_harness import run_cases
import target_training as tr
import target_teacher as teach
class TargetTests(unittest.TestCase):
    def test_curriculum_and_semantics(self):
        train,hold=curriculum(20804)
        self.assertEqual((len(train),len(hold)),(16,12))
        self.assertFalse({x["prompt"] for x in train}&{x["prompt"] for x in hold})
        # Test all pairs for one teacher answer per language and both positive/negative controls.
        for lang in LANGS:
            row=next(x for x in hold if x["family"]==lang)
            self.assertTrue(semantic_pass(lang,row["answer"],row["spec"]))
            wrong=next(x for x in train if x["family"]==lang)
            self.assertFalse(semantic_pass(lang,wrong["answer"],row["spec"]))
    def test_reject_unsafe(self):
        for lang,code in (("ARM64","bl _system"),("ARM64","and w0,w0,w1;ret"),("NEON","vst1q_u8(x,y)"),("Metal","x; device int* p"),("VHDL","x and y; wait")):
            with self.assertRaises((ValueError,SyntaxError)):normalize(lang,code)
    def test_mock_harness_source_and_golden(self):
        for lang in LANGS:
            with tempfile.TemporaryDirectory() as t:
                p=Path(t)/"case";row=next(x for x in curriculum(20804)[1] if x["family"]==lang)
                def command(args,cwd,log,timeout,disk_floor=None):
                    log.write_text("RESULT 0 1\n" if lang!="VHDL" else "test.vhd:1:1:(report note): RESULT 0 1\n")
                    return {"exit_code":0}
                with patch("target_harness.sufficient",return_value=True),patch("target_harness.bounded_run",side_effect=command):
                    r=run_cases(lang,[(row["answer"],row["spec"])],p)
                self.assertEqual(r["passed"],[True]);gold=(p/"golden.bin").read_bytes()
                self.assertEqual(len(gold),65536);self.assertEqual(gold[19*256+42],19^42)
                if lang=="ARM64":self.assertIn("eor w0, w0, w1",(p/"generated.s").read_text())
                if lang=="NEON":self.assertIn("veorq_u8(x, y)",(p/"test.cpp").read_text())
                if lang=="Metal":self.assertIn("kernel void f0",(p/"test.swift").read_text())
                if lang=="VHDL":self.assertIn("x xor y",(p/"test.vhd").read_text())
    def test_regression_and_deferral(self):
        hold=[{"family":"ARM64","spec":["and","x",0]},{"family":"ARM64","spec":["xor","x",0]}]
        raw={"base":["and w0,w0,w1","and w0,w0,w1"],"candidate":["eor w0,w0,w1","eor w0,w0,w1"],"initial_loss":2,"final_loss":1,"heldout_initial_loss":2,"heldout_final_loss":1}
        def cases(lang,data,p):
            if not data:return {"status":"no_candidates","passed":[],"total":0}
            return {"status":"validated","passed":[semantic_pass(lang,x,s) for x,s in data],"total":len(data)}
        with patch("target_training.guardian",return_value={"allowed":True}),patch("target_training.run_cases",side_effect=cases):
            r=tr.score(raw,hold,Path("/tmp"));self.assertEqual(r["status"],"candidate_rejected");self.assertEqual(r["regressions"],1)
        with patch("target_training.guardian",return_value={"allowed":False}),patch("target_training.run_cases",side_effect=cases):
            self.assertEqual(tr.score(raw,hold,Path("/tmp"))["status"],"inconclusive_toolchain")
    def test_teacher_contracts(self):
        for p,m in (("openai","gpt-test"),("claude","claude-test"),("gemini","gemini-test")):
            for lang in LANGS:
                self.assertFalse(teach.plan(p,m,lang,"public")["network"])
                self.assertEqual(teach.plan(p,m,lang,"private")["status"],"local_only")
        opener=Mock();self.assertEqual(teach.probe("openai","gpt-test","Metal","public",opener=opener)["status"],"approval_required");opener.open.assert_not_called()
        payload={"status":"completed","output":[{"type":"message","role":"assistant","content":[{"type":"output_text","text":"x ^ y"}]}]}
        opener.open.return_value=io.BytesIO(json.dumps(payload).encode())
        with patch.dict(teach.os.environ,{"OPENAI_API_KEY":"dummy"},clear=True),patch.object(teach,"disk_floor_ok",return_value=True):
            r=teach.probe("openai","gpt-test","Metal","public",True,opener);self.assertEqual(r["verified_pairs"],65536);self.assertFalse(r["training_ingestion"])
    def test_daily_gate(self):
        with patch("target_training.read",side_effect=lambda path,default: [{"bucket":20804}] if path==tr.R19_HISTORY else default):
            self.assertTrue(tr.today_used(20804,True));self.assertFalse(tr.today_used(20804,False))
    def test_pending_guards(self):
        with patch("target_training.read",return_value={"status":"pending","expires":99999999999}),patch("target_training.PAUSE") as pause,patch("target_training.subprocess.check_output",return_value=b""),patch("target_training.guardian",return_value={"allowed":False}),patch("target_training.run") as run:
            pause.exists.return_value=False
            self.assertEqual(tr.run_pending()["status"],"pending_resource_gate")
            run.assert_not_called()
