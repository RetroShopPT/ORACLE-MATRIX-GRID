import unittest,json
from unittest.mock import patch
from generated_code import parse,emit,verified,curriculum,fingerprint
from code_synthesis import score_and_compile
from external_teacher import plan,review,prepare
from pathlib import Path
class SynthesisTests(unittest.TestCase):
    def test_pure_grammar(self):
        for v in ("system(1)","x; foo()","x << y","x << 9","x + y","x // y","x && y","x ** 2","__import__('os')","x #comment"):
            with self.assertRaises((ValueError,SyntaxError)):parse(v)
        self.assertEqual(emit(parse("(x & 15) | y")),"((x & 15) | y)")
    def test_exhaustive(self):
        self.assertIsNotNone(verified("y ^ x","x ^ y"))
        self.assertIsNone(verified("x & 7","x & 15"))
    def test_separate(self):
        a,b=curriculum(20804);self.assertEqual((len(a),len(b)),(18,12));self.assertFalse({x["prompt"] for x in a}&{x["prompt"] for x in b});self.assertEqual(len(fingerprint(a,b)),64)
    def test_regression_rejection(self):
        hold=[{"family":"Swift","answer":"x"},{"family":"Swift","answer":"y"}]
        raw={"base":["x","x"],"candidate":["y","y"],"initial_loss":2,"final_loss":1,"heldout_initial_loss":2,"heldout_final_loss":1}
        def compiler(lang,cases,p):return {"status":"validated" if cases else "no_candidates","total":len(cases),"passed":len(cases)}
        with patch("code_synthesis.compiler_cases",side_effect=compiler):
            self.assertEqual(score_and_compile(raw,hold,Path("/tmp"))["status"],"candidate_rejected")
    def test_external_contracts(self):
        for p,m in (("openai","gpt-test"),("claude","claude-test"),("gemini","gemini-test")):
            r=prepare(p,m,"pack_nibbles","dummy")
            self.assertNotIn("dummy",r.data.decode())
            self.assertIn("pack",r.data.decode())
            self.assertFalse(plan(p,m,"pack_nibbles","public")["network"])
            self.assertEqual(plan(p,m,"pack_nibbles","private")["status"],"local_only")
    def test_teacher_review(self):
        r=review("chatgpt","extract_bit","(x >> 6) & 1")
        self.assertEqual(r["verified_pairs"],65536);self.assertFalse(r["training_ingestion"])
        self.assertEqual(review("chatgpt","extract_bit","x;evil()")["status"],"rejected")
    def test_external_probe_guards_and_mock(self):
        import io
        from unittest.mock import Mock,patch
        import external_teacher as t
        opener=Mock()
        self.assertEqual(t.probe("openai","gpt-test","extract_bit","public",opener=opener)["status"],"approval_required")
        self.assertEqual(t.probe("openai","gpt-test","extract_bit","private",True,opener)["status"],"local_only")
        opener.open.assert_not_called()
        payloads={"openai":{"status":"completed","output":[{"type":"message","role":"assistant","content":[{"type":"output_text","text":"(x >> 6) & 1"}]}]},"claude":{"content":[{"type":"text","text":"(x >> 6) & 1"}]},"gemini":{"candidates":[{"content":{"parts":[{"text":"(x >> 6) & 1"}]}}]}}
        for p,m in (("openai","gpt-test"),("claude","claude-test"),("gemini","gemini-test")):
            opener.open.return_value=io.BytesIO(json.dumps(payloads[p]).encode())
            with patch.dict(t.os.environ,{t.BRIDGE_PROVIDERS[p]["env"]:"dummy"},clear=True),patch.object(t,"disk_floor_ok",return_value=True):
                r=t.probe(p,m,"extract_bit","public",True,opener)
                self.assertEqual(r["status"],"semantic_candidate_review_required");self.assertFalse(r["training_ingestion"])
    def test_daily_gate(self):
        import code_synthesis as c
        from unittest.mock import patch
        with patch.object(c,"PAUSE") as pause:
            pause.exists.return_value=True;self.assertEqual(c.run(auto=True)["status"],"paused")
