import json, tempfile, unittest, os
from pathlib import Path
from platform_operations import save_checkpoint,recover,regular_read,dashboard_checks,check_png,run_swarm,ARTIFACTS,PRIVATE
class OperationsTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name).resolve()
        self.cp=self.root/"checkpoints";self.file=self.root/"release-readiness.json"
        self.data={"protocol_sections":37,"platform_engines":[{"name":str(i)} for i in range(18)],"release_ready":False}
        self.file.write_text(json.dumps(self.data))
    def tearDown(self):self.temp.cleanup()
    def test_checkpoint_recovery(self):
        save_checkpoint(self.root,self.file.name,self.cp)
        self.assertEqual(recover(self.root,self.file.name,self.cp,True)["status"],"healthy_no_change")
        self.file.write_text("corrupt")
        self.assertEqual(recover(self.root,self.file.name,self.cp)["status"],"recoverable")
        self.assertEqual(self.file.read_text(),"corrupt")
        self.assertTrue(recover(self.root,self.file.name,self.cp,True)["changed"])
        self.assertEqual(json.loads(self.file.read_text()),self.data)
    def test_corrupt_checkpoint(self):
        save_checkpoint(self.root,self.file.name,self.cp)
        p=self.cp/(self.file.name+".json");v=json.loads(p.read_text());v["sha256"]="bad";p.write_text(json.dumps(v))
        self.file.write_text("invalid")
        with self.assertRaises(ValueError):recover(self.root,self.file.name,self.cp,True)
        self.assertEqual(self.file.read_text(),"invalid")
    def test_symlink_refused(self):
        target=self.root/"target";target.write_text("preserve")
        self.file.unlink();self.file.symlink_to(target)
        with self.assertRaises(OSError):regular_read(self.root,self.file.name)
        with self.assertRaises(ValueError):recover(self.root,self.file.name,self.cp,True)
        self.assertEqual(target.read_text(),"preserve")
    def test_nonallowlisted_recovery(self):
        with self.assertRaises(ValueError):recover(self.root,"source.swift",self.cp,True)
    def test_html_structure(self):
        html=b"<h1>ORACLE Control Center</h1><h2>Release readiness</h2><h2>Universal Intelligence Platform</h2><table></table><table></table><table></table>"
        self.assertTrue(dashboard_checks(html)["passed"])
        self.assertFalse(dashboard_checks(html+b"<script>bad</script>")["passed"])
        self.assertFalse(dashboard_checks(html+b'<img src="https://example.invalid/x">')["passed"])
    def test_parallel_gate(self):
        self.assertFalse(run_swarm(self.root,True,False)["executed"])
    def test_parallel_fixture(self):
        (self.root/"control-center.html").write_text("<h1>ORACLE Control Center</h1><h2>Release readiness</h2><h2>Universal Intelligence Platform</h2><table></table><table></table><table></table>")
        p=self.root/"platform/platform-status.json";p.parent.mkdir();p.write_text(json.dumps({"engines":[{}]*18,"twin":{}}))
        for rel in PRIVATE:
            p=self.root/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_text("fixture");p.chmod(0o600)
        res=run_swarm(self.root,True,True)
        self.assertTrue(res["parallel"]);self.assertTrue(res["all_passed"])
    def test_stale_checkpoint(self):
        save_checkpoint(self.root,self.file.name,self.cp)
        p=self.cp/(self.file.name+".json");v=json.loads(p.read_text());v["created"]="2000-01-01T00:00:00+00:00";p.write_text(json.dumps(v))
        self.file.write_text("invalid")
        with self.assertRaises(ValueError):recover(self.root,self.file.name,self.cp,True)
    def test_png_bad_header(self):
        with self.assertRaises(ValueError):check_png(b"bad")
