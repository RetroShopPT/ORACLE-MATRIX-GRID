import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import training_engine as t
import github_provenance as g
class TrainingTests(unittest.TestCase):
    def test_domain(self):
        r=t.train()
        self.assertTrue(r["passed"]);self.assertEqual(r["domain_correct"],r["samples"])
        self.assertEqual(r["holdout_correct"],r["holdout_samples"])
    def test_disjoint(self):
        a,b=t.split(t.dataset())
        self.assertTrue(a and b);self.assertFalse(set(x for x,_ in a)&set(x for x,_ in b))
    def test_private_guard(self):
        for row,label in t.dataset():
            if row[1]!="public":self.assertNotEqual(label,"authorized_connector_review")
    def test_invalid_tree(self):
        with self.assertRaises(ValueError):t.predict({"feature":99},["generation"])
    def test_bad_artifact(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"file";p.write_text("{}");p.chmod(0o644)
            with self.assertRaises(ValueError):t.safe_read(p)
    def test_resource_gate(self):
        with tempfile.TemporaryDirectory() as d,patch.object(t,"disk_floor_ok",return_value=False):
            self.assertEqual(t.cycle(Path(d),Path(d))["status"],"deferred")
    def test_reject_remote_branch(self):
        with self.assertRaises(ValueError):g.remote_sha("Owner/Repo",Path("."),"--upload-pack")
    def test_github_no_remote_by_default(self):
        with patch.object(g,"project_checkout",return_value=(Path("."),"Owner/Repo")),patch.object(g,"git_summary",return_value={"branch":"main","commit":"a"*40,"tracked_changed_entries":0}),patch.object(g,"remote_sha") as remote:
            self.assertFalse(g.verify("ORACLE",".")["remote_verified"]);remote.assert_not_called()
    def test_github_verified(self):
        with patch.object(g,"project_checkout",return_value=(Path("."),"Owner/Repo")),patch.object(g,"git_summary",return_value={"branch":"main","commit":"a"*40,"tracked_changed_entries":0}),patch.object(g,"remote_sha",return_value="a"*40):
            self.assertTrue(g.verify("ORACLE",".",True)["matches"])
