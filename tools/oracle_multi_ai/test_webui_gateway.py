import unittest
import webui_gateway as g
import json
from unittest.mock import patch

class Tests(unittest.TestCase):
    def test_models_no_cloud(self):
        with patch.object(g.muse,"qualified",return_value=False):
            self.assertEqual(len(g.list_models()["data"]),4)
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
    def test_sse_payload(self):
        chunks=g.payload("oracle-grid-status","ok",True)
        self.assertEqual(chunks[-1]["choices"][0]["finish_reason"],"stop")
if __name__=="__main__":unittest.main()
