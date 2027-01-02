import datetime as dt, json, os, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import codex_bridge as c
class Tests(unittest.TestCase):
    def test_explicit_consent(self):
        with self.assertRaises(ValueError):c.qualify(allow_plan=False,runner=lambda *a,**kw:self.fail("dispatch"))
    def test_synthetic_answer(self):
        r=[{"type":"item.completed","item":{"type":"agent_message","text":c.EXPECTED}},{"type":"turn.completed"}]
        c.verify_events("\n".join(json.dumps(x) for x in r))
        r.insert(0,{"type":"item.started","item":{"type":"command_execution"}})
        with self.assertRaises(ValueError):c.verify_events("\n".join(json.dumps(x) for x in r))
    def test_fail_incomplete(self):
        with self.assertRaises(ValueError):c.verify_events('{"type":"turn.completed"}')
    def test_environment_no_keys(self):
        with patch.dict(os.environ,{"OPENAI_API_KEY":"fixture","CODEX_ACCESS_TOKEN":"fixture","ANTHROPIC_AUTH_TOKEN":"fixture","OPENAI_BASE_URL":"https://invalid","HTTP_PROXY":"https://invalid"}):
            x=c.isolated_env(Path("fixture"))
            for k in ["OPENAI_API_KEY","CODEX_ACCESS_TOKEN","ANTHROPIC_AUTH_TOKEN","OPENAI_BASE_URL","HTTP_PROXY"]:self.assertNotIn(k,x)
    def test_args_fixed(self):
        x=c.exec_args(Path("fixture"),Path("empty"))
        self.assertIn("read-only",x);self.assertIn("shell_tool",x);self.assertIn("--no-subagents",x);self.assertIn(c.TASK,x)
        self.assertNotIn("--dangerously-bypass-approvals-and-sandbox",x)
    def test_receipt_is_not_live_login(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);b=c.binary(root);b.parent.mkdir(parents=True);b.write_bytes(b"fixture")
            self.assertEqual(c.status(root)["qualification"],"not_qualified")
            c.write_receipt(root,"qualified",True)
            s=c.status(root);self.assertTrue(s["auth_verified"]);self.assertEqual(s["qualification"],"qualified")
            self.assertFalse(s["automatic_dispatch"]);self.assertFalse(s["api_key_mode"])
            c.receipt_path(root).write_text('{"schema":"invalid"}')
            self.assertEqual(c.status(root)["qualification"],"not_qualified")
if __name__=="__main__":unittest.main()
