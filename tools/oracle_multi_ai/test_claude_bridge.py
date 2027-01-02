import json, tempfile, unittest, os
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch
import claude_bridge as c
class Tests(unittest.TestCase):
    def test_auth_status_never_trusts_api(self):
        for method in ("none","api_key","console","unknown"):
            r=c.normalize({"loggedIn":True,"authMethod":method,"subscriptionType":"pro"})
            self.assertFalse(r["plan_eligible"])
    def test_eligible_account(self):
        r=c.normalize({"loggedIn":True,"authMethod":"claude.ai","subscriptionType":"pro","email":"private@example.invalid","token":"fake"})
        self.assertTrue(r["plan_eligible"])
        self.assertNotIn("private",json.dumps(r));self.assertNotIn("fake",json.dumps(r))
    def test_no_login(self):
        self.assertFalse(c.normalize({"loggedIn":False,"authMethod":"none"})["plan_eligible"])
    def test_env_no_credentials(self):
        with patch.dict(os.environ,{"ANTHROPIC_API_KEY":"fixture","CLAUDE_CODE_OAUTH_TOKEN":"fixture","ANTHROPIC_BASE_URL":"https://invalid","HTTP_PROXY":"https://invalid"}):
            x=c.env_for(Path("fixture"))
            for k in ("ANTHROPIC_API_KEY","CLAUDE_CODE_OAUTH_TOKEN","ANTHROPIC_BASE_URL","HTTP_PROXY"):self.assertNotIn(k,x)
    def test_receipt_reads_status_only(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);exe=root/"fixture.exe";exe.write_bytes(b"fixture")
            with patch.object(c,"binary",return_value=exe):
                self.assertFalse(c.status(root)["auth_checked"])
                c.write_receipt(root,c.normalize({"loggedIn":True,"authMethod":"claude.ai","subscriptionType":"max"}))
                s=c.status(root);self.assertTrue(s["plan_eligible"]);self.assertFalse(s["automatic_dispatch"])
                c.receipt_path(root).write_text('{"schema":"invalid"}')
                self.assertFalse(c.status(root)["auth_checked"])
    def test_manual_review_requires_both_flags(self):
        for a,b in [(False,False),(True,False),(False,True)]:
            with self.assertRaises(ValueError):c.proposal("synthetic",confirm_included_plan=a,reviewed_public=b,auth_check=lambda *_:self.fail("unexpected auth"))
        with self.assertRaises(ValueError):c.proposal("password: fake",confirm_included_plan=True,reviewed_public=True,auth_check=lambda *_:self.fail("unexpected auth"))
    def test_manual_review_isolated(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            def runner(args,**kw):
                self.assertIn("--safe-mode",args);self.assertIn("--strict-mcp-config",args);self.assertIn("--no-session-persistence",args)
                self.assertEqual(args[args.index("--tools")+1],"")
                self.assertEqual(json.loads(args[args.index("--settings")+1]),{"fastMode":False})
                self.assertEqual(args[args.index("--model")+1],"haiku")
                self.assertNotIn("ANTHROPIC_API_KEY",kw["env"]);self.assertNotEqual(kw["cwd"],str(root))
                self.assertTrue((root/"oracle-claude-task.lock").exists())
                return SimpleNamespace(returncode=0,stdout=json.dumps({"is_error":False,"subtype":"success","result":"ok"}))
            ans=c.proposal("synthetic",root=root,confirm_included_plan=True,reviewed_public=True,runner=runner,auth_check=lambda r:{"plan_eligible":True})
            self.assertEqual(ans["answer"],"ok");self.assertFalse(ans["automatic_dispatch"])
            self.assertFalse((root/"oracle-claude-task.lock").exists())
    def test_smoke_once(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);exe=root/"fixture.exe";exe.write_bytes(b"fixture")
            with patch.object(c,"binary",return_value=exe):
                c.write_receipt(root,c.normalize({"loggedIn":True,"authMethod":"claude.ai","subscriptionType":"max"}))
                with self.assertRaises(ValueError):c.smoke(root=root,send=lambda *a,**k:self.fail("unexpected send"))
                s=c.smoke(root=root,confirm_included_plan=True,send=lambda *a,**k:{"answer":c.SMOKE_MARKER})
                self.assertTrue(s["smoke_passed"])
                with self.assertRaises(FileExistsError):c.smoke(root=root,confirm_included_plan=True,send=lambda *a,**k:self.fail("repeat"))
    def test_smoke_failure_not_qualified(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            with self.assertRaises(ValueError):c.smoke(root=root,confirm_included_plan=True,send=lambda *a,**k:{"answer":"not expected"})
            self.assertFalse(c.status(root)["smoke_passed"])
            with self.assertRaises(FileExistsError):c.smoke(root=root,confirm_included_plan=True,send=lambda *a,**k:self.fail("repeat"))
if __name__=="__main__":unittest.main()
