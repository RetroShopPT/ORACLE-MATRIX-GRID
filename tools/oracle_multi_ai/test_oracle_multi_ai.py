import unittest
import urllib.error
from unittest.mock import patch
import oracle_multi_ai as m

ENV = {k:v for p in m.PROVIDERS.values() for k,v in [(p.key_var,"fixture-key-not-real"),(p.model_var,"fixture-model")]}
PROMPT = "Synthetic exercise: 2+2?"
SAMPLES = {
    "openai":{"status":"completed","output":[{"type":"message","content":[{"type":"output_text","text":"4"}]}],"usage":{"total_tokens":12}},
    "grok":{"status":"completed","output":[{"type":"message","content":[{"type":"output_text","text":"4"}]}]},
    "meta":{"choices":[{"finish_reason":"stop","message":{"content":"4"}}]},
    "claude":{"stop_reason":"end_turn","content":[{"type":"text","text":"4"}]},
    "gemini":{"candidates":[{"finishReason":"STOP","content":{"parts":[{"text":"private reasoning","thought":True},{"text":"4"}]}}]},
}
def fake(url, headers, body):
    name = next(n for n,p in m.PROVIDERS.items() if url.startswith(p.endpoint))
    assert "fixture-key-not-real" in headers.get("Authorization", headers.get("x-api-key", headers.get("x-goog-api-key","")))
    assert "2+2?" in str(body)
    assert not any(k in body for k in ("tools","previous_response_id"))
    return SAMPLES[name]
class Tests(unittest.TestCase):
    def test_all_protocols(self):
        r=m.compare(PROMPT,list(m.PROVIDERS),max_calls=5,allow_cloud=True,reviewed_public=True,env=ENV,send=fake)
        self.assertEqual(len(r["proposals"]),5)
        self.assertEqual(r["comparison"],"identical_text")
        self.assertFalse(r["verified"])
        self.assertFalse(r["learning_promotion"])
        self.assertTrue(all(p["answer"]=="4" for p in r["proposals"]))
        self.assertNotIn("fixture-key-not-real",str(r))
    def test_cloud_disabled(self):
        with self.assertRaises(m.GateError): m.compare(PROMPT,["meta"],env=ENV,send=self.forbidden)
    def test_classification(self):
        with self.assertRaises(m.GateError): m.compare(PROMPT,["meta"],allow_cloud=True,env=ENV,send=self.forbidden)
    def test_limit_no_partial_send(self):
        with self.assertRaises(m.GateError): m.compare(PROMPT,["meta","grok","openai"],allow_cloud=True,reviewed_public=True,env=ENV,send=self.forbidden)
    def test_missing_config_no_partial_send(self):
        with self.assertRaises(m.GateError): m.compare(PROMPT,["meta","grok"],allow_cloud=True,reviewed_public=True,env={},send=self.forbidden)
    def test_secret(self):
        with self.assertRaises(m.GateError): m.compare("password: fake-secret",["meta"],allow_cloud=True,reviewed_public=True,env=ENV,send=self.forbidden)
    def test_oversize(self):
        with self.assertRaises(m.GateError): m.compare("x"*4097,["meta"],allow_cloud=True,reviewed_public=True,env=ENV,send=self.forbidden)
    def test_duplicate(self):
        with self.assertRaises(m.GateError): m.compare(PROMPT,["meta","meta"],allow_cloud=True,reviewed_public=True,env=ENV,send=self.forbidden)
    def test_token_limit(self):
        with self.assertRaises(m.GateError): m.compare(PROMPT,["meta"],max_tokens=513,allow_cloud=True,reviewed_public=True,env=ENV,send=self.forbidden)
    def test_http_failure_redacted(self):
        def fail(*args): raise urllib.error.HTTPError("https://example.invalid",429,"secret",{},__import__("io").BytesIO(b"secret"))
        r=m.compare(PROMPT,["meta"],allow_cloud=True,reviewed_public=True,env=ENV,send=fail)
        self.assertEqual(r["proposals"][0]["error"],"HTTP_429")
        self.assertNotIn("secret",str(r))
    def test_bad_finish(self):
        with self.assertRaises(ValueError): m.parse("meta",{"choices":[{"finish_reason":"length","message":{"content":"4"}}]})
    def test_status_no_network(self):
        with patch.object(m.urllib.request,"build_opener",side_effect=AssertionError):
            r=m.readiness(ENV)
        self.assertTrue(r["provider_configuration"]["meta"]["key_present"])
        self.assertNotIn("fixture-key-not-real",str(r))
    def test_differing_proposals_stay_unverified(self):
        def differing(url,headers,body):
            return {"choices":[{"finish_reason":"stop","message":{"content":"5"}}]} if "meta.ai" in url else fake(url,headers,body)
        r=m.compare(PROMPT,["openai","meta"],allow_cloud=True,reviewed_public=True,env=ENV,send=differing)
        self.assertEqual(r["comparison"],"independent_review_required")
        self.assertFalse(r["verified"])
    def test_redirect_denied(self):
        self.assertIsNone(m.NoRedirect().redirect_request(None,None,302,"",{},"https://other.invalid"))
    def forbidden(self,*args): self.fail("unexpected network dispatch")
if __name__=="__main__": unittest.main()
