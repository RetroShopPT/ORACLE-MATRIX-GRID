import io,json,unittest
from unittest.mock import patch,Mock
import hybrid_bridge as b
class BridgeTests(unittest.TestCase):
    def test_local_private(self):
        for kind in ("private","local_only"):
            self.assertEqual(b.plan(kind,"development")["external_candidates"],[])
        self.assertEqual(len(b.plan("public","review")["external_candidates"]),3)
    def test_no_consent(self):
        t=Mock()
        self.assertFalse(b.probe("claude","claude-test",opener=t)["network"])
        t.open.assert_not_called()
    def test_no_credential(self):
        with patch.dict(b.os.environ,{},clear=True),patch.object(b,"disk_floor_ok",return_value=True):
            self.assertEqual(b.probe("gemini","gemini-test",True)["status"],"credential_not_configured")
    def test_request(self):
        for provider,model in (("claude","claude-test"),("gemini","gemini-test")):
            r=b.request_for(provider,model,"synthetic-key")
            self.assertEqual(r.get_method(),"POST");self.assertIn(b.PUBLIC_TASK,r.data.decode())
            self.assertNotIn("synthetic-key",r.data.decode())
        with self.assertRaises(ValueError):b.request_for("gemini","gemini-../x","key")
    def test_decode(self):
        self.assertTrue(b.decode("claude",json.dumps({"content":[{"type":"text","text":"42"}]})))
        self.assertTrue(b.decode("gemini",json.dumps({"candidates":[{"content":{"parts":[{"text":"42"}]}}]})))
        self.assertFalse(b.decode("claude",json.dumps({"content":[{"type":"text","text":"run a command"}]})))
    def test_mock_transport(self):
        for p,m,payload in (("claude","claude-test",{"content":[{"type":"text","text":"42"}]}),("gemini","gemini-test",{"candidates":[{"content":{"parts":[{"text":"42"}]}}]})):
            opener=Mock();opener.open.return_value=io.BytesIO(json.dumps(payload).encode())
            with patch.dict(b.os.environ,{b.PROVIDERS[p]["env"]:"test-key"},clear=True),patch.object(b,"disk_floor_ok",return_value=True):
                self.assertEqual(b.probe(p,m,True,opener)["status"],"validated_synthetic_answer")
    def test_redirect(self):
        with self.assertRaises(ValueError):b.NoRedirect().redirect_request(None,None,None,None,None)

class InteractionsTests(unittest.TestCase):
    def test_request(self):
        r=b.request_for("gemini-interactions","gemini-4-hydrogen","dummy")
        d=json.loads(r.data)
        self.assertEqual(r.full_url,"https://generativelanguage.googleapis.com/v1beta/interactions")
        self.assertFalse(d["store"]);self.assertEqual(d["generation_config"]["max_output_tokens"],128)
    def test_response(self):
        d={"status":"completed","steps":[{"type":"model_output","content":[{"type":"text","text":"42"}]}]}
        self.assertTrue(b.decode("gemini-interactions",json.dumps(d)))
        d["status"]="in_progress";self.assertFalse(b.decode("gemini-interactions",json.dumps(d)))

class KeychainTests(unittest.TestCase):
    def test_keychain_never_without_consent(self):
        with patch.object(b,"keychain_key") as key:
            b.probe("gemini-interactions","gemini-4-hydrogen",False,use_keychain=True)
            key.assert_not_called()
    def test_keychain_missing(self):
        with patch.object(b,"disk_floor_ok",return_value=True),patch.object(b,"keychain_key",return_value="") as key:
            self.assertEqual(b.probe("claude","claude-test",True,use_keychain=True)["status"],"credential_not_configured")
            key.assert_called_once_with("claude")

class WolframTests(unittest.TestCase):
    def test_synthetic(self):
        r=b.request_for("wolfram","short-answers","dummy")
        self.assertEqual(r.get_method(),"GET")
        self.assertTrue(r.full_url.startswith("https://api.wolframalpha.com/v1/result?"))
        self.assertTrue(b.decode("wolfram",b"42"))
        self.assertFalse(b.decode("wolfram",b"unexpected"))
    def test_wolfram_keychain(self):
        fake=Mock(stdout=b"dummy")
        with patch.object(b.subprocess,"run",return_value=fake) as run:
            self.assertEqual(b.keychain_key("wolfram"),"dummy")
            self.assertIn("wolfram",run.call_args.args[0])

class OpenAIResponsesTests(unittest.TestCase):
    def test_request(self):
        r=b.request_for("openai","gpt-test","dummy")
        d=json.loads(r.data)
        self.assertEqual(r.full_url,"https://api.openai.com/v1/responses")
        self.assertFalse(d["store"]);self.assertEqual(d["tools"],[])
        self.assertNotIn("dummy",r.data.decode())
    def test_response(self):
        d={"status":"completed","output":[{"type":"message","role":"assistant","content":[{"type":"output_text","text":"42"}]}]}
        self.assertTrue(b.decode("openai",json.dumps(d)))
        d["status"]="incomplete";self.assertFalse(b.decode("openai",json.dumps(d)))
    def test_no_consent(self):
        with patch.object(b,"keychain_key") as key:
            self.assertFalse(b.probe("openai","gpt-test",False,use_keychain=True)["network"]);key.assert_not_called()
