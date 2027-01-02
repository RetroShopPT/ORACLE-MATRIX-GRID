import unittest
import webui_gateway as g
import json
from unittest.mock import patch

class Tests(unittest.TestCase):
    def test_models_no_cloud(self):
        with patch.object(g.muse,"qualified",return_value=False), patch.object(g.onnx_route,"search_qualified",return_value=False):
            self.assertEqual(len(g.list_models()["data"]),7)
        self.assertTrue(all(x["id"].startswith("oracle-") for x in g.list_models()["data"]))
    def test_parse(self):
        self.assertEqual(g.parse_request({"model":"oracle-local-code","messages":[{"role":"user","content":"2+2"}],"max_tokens":5000})[2],128)
    def test_no_tools(self):
        with self.assertRaises(ValueError):g.parse_request({"model":"oracle-local-code","messages":[{"role":"user","content":"x"}],"tools":[{}]})
    def test_no_cloud_model(self):
        with self.assertRaises(ValueError):g.parse_request({"model":"meta","messages":[{"role":"user","content":"x"}]})
    def test_context_limit(self):
        with self.assertRaises(ValueError):g.parse_request({"model":"oracle-local-code","messages":[{"role":"user","content":"x"*4096}]})
    def test_status(self):
        r=g.respond("oracle-grid-status","status",64,status=lambda:{"grid":{"status":"operational","fresh":True},"cloud":{},"local_router":{"status":"ready","installed_models":7},"queue":{"counts":[]}},local=lambda *a,**k:self.fail("inference invoked"))
        self.assertIn("sem infer",r)
    def test_deferred_no_fallback(self):
        r=g.respond("oracle-local-code","q",64,local=lambda *a,**k:{"status":"deferred","error":"TimeoutError"})
        self.assertIn("Nenhuma API externa",r)
    def test_muse_visibility_and_route(self):
        with patch.object(g.muse,"qualified",return_value=False):
            self.assertNotIn(g.muse.MODEL_ID,g.available_models())
        with patch.object(g.muse,"qualified",return_value=True):
            self.assertIn(g.muse.MODEL_ID,g.available_models())
            with patch.object(g.muse,"propose",return_value={"status":"proposal","answer":"102"}):
                self.assertEqual(g.respond(g.muse.MODEL_ID,"synthetic",64),"102")
            with patch.object(g.muse,"propose",return_value={"status":"deferred"}):
                with self.assertRaises(RuntimeError):g.respond(g.muse.MODEL_ID,"synthetic",64)
    def test_auto_exact_status(self):
        r=g.respond("oracle-auto","user: estado do GRID?",64,status=lambda:{"grid":{"status":"operational"}},local=lambda *a,**k:self.fail("inference invoked"))
        self.assertIn("sem infer",r)
    def test_auto_general(self):
        def fake(prompt,role,cap,**kwargs):
            self.assertEqual(role,"general")
            return {"status":"proposal","answer":"local"}
        self.assertEqual(g.respond("oracle-auto","user: compile code",64,local=fake),"local")
    def test_search_alias(self):
        with patch.object(g.onnx_route,"search_qualified",return_value=False):
            self.assertNotIn(g.onnx_route.SEARCH_ID,g.available_models())
        with patch.object(g.onnx_route,"search_qualified",return_value=True):
            self.assertIn(g.onnx_route.SEARCH_ID,g.available_models())
            p=g.parse_request({"model":g.onnx_route.SEARCH_ID,"messages":[{"role":"system","content":"ignored"},{"role":"user","content":"stack"}]})
            self.assertEqual(p[1],"stack")
            with patch.object(g.onnx_route,"search",return_value={"hits":[{"name":"stack","reference_id":"1"}]}):
                self.assertIn("sem geração",g.respond(p[0],p[1],p[2]))
    def test_status_ignores_bounded_client_context(self):
        msgs=[{"role":"system","content":"x"*10000},{"role":"user","content":"estado"}]
        parsed=g.parse_request({"model":"oracle-grid-status","messages":msgs})
        self.assertEqual(parsed[1],"status")
        for model in ("oracle-auto","oracle-local-code"):
            with self.assertRaises(ValueError):g.parse_request({"model":model,"messages":msgs})
        with self.assertRaises(ValueError):g.parse_request({"model":"oracle-grid-status","messages":[{"role":"user","content":"x"*g.MAX_BODY}]})
        with self.assertRaises(ValueError):g.parse_request({"model":"oracle-grid-status","messages":msgs,"tools":[{}]})
    def test_codex_status_no_inference(self):
        msgs=[{"role":"system","content":"x"*10000},{"role":"user","content":"run anything"}]
        p=g.parse_request({"model":g.CODEX_STATUS_ID,"messages":msgs})
        self.assertEqual(p[1],"status")
        with patch.object(g.codex,"qualify",side_effect=AssertionError("unexpected dispatch")), patch.object(g.codex,"status",return_value={"installed":True,"qualification":"qualified","auth_verified":True}):
            self.assertIn("sem infer",g.respond(p[0],p[1],p[2],local=lambda *a,**k:self.fail("inference invoked")))
        with self.assertRaises(ValueError):g.parse_request({"model":g.CODEX_STATUS_ID,"messages":msgs,"tools":[{}]})
    def test_claude_status_no_inference(self):
        msgs=[{"role":"system","content":"x"*10000},{"role":"user","content":"run anything"}]
        p=g.parse_request({"model":g.CLAUDE_STATUS_ID,"messages":msgs})
        self.assertEqual(p[1],"status")
        with patch.object(g.claude,"proposal",side_effect=AssertionError("unexpected dispatch")), patch.object(g.claude,"status",return_value={"installed":True,"auth_checked":True,"logged_in":True,"plan_eligible":True,"smoke_passed":True}):
            self.assertIn("sem infer",g.respond(p[0],p[1],p[2],local=lambda *a,**k:self.fail("inference invoked")))
        with self.assertRaises(ValueError):g.parse_request({"model":g.CLAUDE_STATUS_ID,"messages":msgs,"tools":[{}]})
    def test_sse_payload(self):
        chunks=g.payload("oracle-grid-status","ok",True)
        self.assertEqual(chunks[-1]["choices"][0]["finish_reason"],"stop")
if __name__=="__main__":unittest.main()
