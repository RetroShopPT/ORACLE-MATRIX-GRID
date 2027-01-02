"""Offline regression tests for the strictly aggregate-only transfer."""
import datetime as dt, json, os, tempfile, unittest
from pathlib import Path
from snapshot_transfer import validation, accept_snapshot, check_ip
def fixture():
    return dict(schema="oracle-readonly-snapshot-v1",generated_at=dt.datetime.now(dt.timezone.utc).isoformat(),grid_status="operational",queue_counts={"queued":1},local_model_count=0,cloud_calls=0,fresh=True,onnx_search_qualified=True,onnx_intent_qualified=False,muse_downloaded=False,muse_qualified=False,production_dispatch=False)
class TransferTest(unittest.TestCase):
    def test_valid(self):
        validation(fixture())
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"oracle-snapshot.json"; x=fixture();accept_snapshot(p,x)
            self.assertEqual(json.loads(p.read_text()),x)
            with self.assertRaises(ValueError):accept_snapshot(p,x)
    def test_optional_codex_aggregate(self):
        validation(dict(fixture(),codex_qualified=True))
        with self.assertRaises(ValueError):validation(dict(fixture(),codex_qualified="true"))
    def test_optional_claude_aggregate(self):
        validation(dict(fixture(),claude_installed=True,claude_plan_ready=True,claude_smoke_passed=True))
        for k in ("claude_installed","claude_plan_ready","claude_smoke_passed"):
            with self.assertRaises(ValueError):validation(dict(fixture(),**{k:"true"}))
    def test_unknown_field(self):
        with self.assertRaises(ValueError):validation(dict(fixture(),prompt="no"))
    def test_no_cloud_or_dispatch(self):
        for x in [dict(fixture(),cloud_calls=1),dict(fixture(),production_dispatch=True)]:
            with self.assertRaises(ValueError):validation(x)
    def test_stale_future(self):
        for seconds in (-301,31):
            x=fixture();x["generated_at"]=(dt.datetime.now(dt.timezone.utc)+dt.timedelta(seconds=seconds)).isoformat()
            with self.assertRaises(ValueError):validation(x)
    def test_strict_counts_and_booleans(self):
        for x in [dict(fixture(),queue_counts={"user":1}),dict(fixture(),queue_counts={"queued":True}),dict(fixture(),fresh=1),dict(fixture(),local_model_count=-1)]:
            with self.assertRaises(ValueError):validation(x)
    def test_tailnet_only(self):
        self.assertEqual(check_ip("100.64.0.1"),"100.64.0.1")
        for ip in ["127.0.0.1","8.8.8.8","192.168.1.1","::1"]:
            with self.assertRaises(ValueError):check_ip(ip)
    def test_symlink(self):
        with tempfile.TemporaryDirectory() as d:
            t=Path(d)/"existing";t.write_text("unchanged")
            p=Path(d)/"oracle-snapshot.json"
            try:p.symlink_to(t)
            except (OSError,NotImplementedError):self.skipTest("symlink creation not permitted")
            with self.assertRaises(ValueError):accept_snapshot(p,fixture())
            self.assertEqual(t.read_text(),"unchanged")
if __name__=="__main__":unittest.main()
