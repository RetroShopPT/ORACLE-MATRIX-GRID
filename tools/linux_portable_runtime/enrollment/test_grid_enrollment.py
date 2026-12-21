"""Synthetic tests for explicit opt-in on the existing coordinator."""
import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import grid_host as g
class EnrollmentTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.pki=self.root/"pki";self.pki.mkdir()
        self.addCleanup(patch.stopall)
        patch.object(g,"ROOT",self.root).start()
        patch.object(g,"PKI",self.pki).start()
        (self.pki/"windows-01.hmac").write_text("1"*64)
        (self.pki/"client.pin").write_text("2"*64)
        for f in self.pki.iterdir():f.chmod(0o600)
    def enable(self,key="3"*64,pin="4"*64):
        (self.root/"ENABLE_LINUX_01").touch()
        (self.pki/"linux-01.hmac").write_text(key)
        (self.pki/"linux-01.pin").write_text(pin)
        (self.pki/"linux-01.hmac").chmod(0o600)
    def test_windows_only_default(self):
        self.enable();(self.root/"ENABLE_LINUX_01").unlink()
        self.assertEqual([x[0] for x in g.node_credentials()],["windows-01"])
    def test_missing_identity_fail_closed(self):
        (self.root/"ENABLE_LINUX_01").touch()
        with self.assertRaises(OSError):g.node_credentials()
    def test_duplicate_hmac_rejected(self):
        self.enable(key="1"*64)
        with self.assertRaises(RuntimeError):g.node_credentials()
    def test_duplicate_pin_rejected(self):
        self.enable(pin="2"*64)
        with self.assertRaises(RuntimeError):g.node_credentials()
    def test_bad_pin_rejected(self):
        self.enable(pin="x"*64)
        with self.assertRaises(RuntimeError):g.node_credentials()
    def test_explicit_enrollment(self):
        self.enable()
        self.assertEqual([x[0] for x in g.node_credentials()],["windows-01","linux-01"])
    @patch.object(g.subprocess,"Popen")
    @patch.object(g,"port_open",side_effect=[False,True])
    def test_server_uses_unique_identity(self,port,popen):
        self.enable();g.ensure_server("100.64.0.1")
        args=popen.call_args.args[0]
        self.assertIn("linux-01="+str(self.pki/"linux-01.hmac"),args)
        self.assertEqual(args.count("--node-key"),2)
    @patch.object(g,"run_json")
    def test_cycle_uses_existing_scheduler(self,run):
        self.enable()
        run.side_effect=[{"status":"idle"},{"status":"review_only","archive":{}},{"status":"idle"},{"status":"idle"}]
        g.one_cycle("100.64.0.1")
        args=run.call_args_list[1].args
        self.assertEqual(args.count("--enrolled"),2)
        self.assertIn("linux-01",args)
    @patch.object(g.subprocess,"Popen")
    @patch.object(g,"port_open",return_value=True)
    def test_existing_listener_not_restarted(self,port,popen):
        self.enable();g.ensure_server("100.64.0.1")
        popen.assert_not_called()
if __name__=="__main__":unittest.main()
