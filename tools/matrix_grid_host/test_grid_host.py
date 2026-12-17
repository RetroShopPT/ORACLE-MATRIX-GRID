import os
import shutil
import tempfile
import unittest
from pathlib import Path
import grid_host as g
TAIL={"running":True,"ip":"100.91.1.2","peer_count":0}
FREE=27*g.GIB
class HostTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)/"state"
    def test_tail_no_peers(self):
        r=g.tail_fields({"BackendState":"Running","TailscaleIPs":["100.91.1.2"],"Peer":{}})
        self.assertEqual(r,TAIL)
    def test_tail_reject_public(self):
        self.assertIsNone(g.tail_fields({"BackendState":"Running","TailscaleIPs":["8.8.8.8"]})["ip"])
    def test_dry(self):
        self.assertFalse(g.doctor(self.root,TAIL,FREE)["private_state_ready"])
        self.assertFalse(self.root.exists())
    def test_disk_gate(self):
        with self.assertRaises(ValueError):g.prepare(self.root,TAIL,25*g.GIB)
        self.assertFalse(self.root.exists())
    def test_stopped(self):
        with self.assertRaises(ValueError):g.prepare(self.root,{"running":False,"ip":None,"peer_count":0},FREE)
        self.assertFalse(self.root.exists())
    def test_no_overwrite(self):
        self.root.mkdir();p=self.root/"windows-01.key";p.write_text("unchanged")
        with self.assertRaises(ValueError):g.prepare(self.root,TAIL,FREE)
        self.assertEqual(p.read_text(),"unchanged")
    def test_generate_and_validate(self):
        if not shutil.which("openssl"):self.skipTest("openssl missing")
        d=g.prepare(self.root,TAIL,FREE,Path(shutil.which("openssl")))
        self.assertTrue(d["private_state_ready"])
        self.assertTrue(d["certificate_bind_matches"])
        self.assertFalse(d["listener_started"])
        self.assertFalse(d["enrollment_performed"])
        self.assertNotIn(TAIL["ip"],str(d))
        self.assertEqual(self.root.stat().st_mode & 0o777,0o700)
        for file in ("ca-key.pem","tls-key.pem","windows-01.key","windows-02.key"):
            self.assertEqual((self.root/file).stat().st_mode & 0o777,0o600)
        self.assertNotEqual((self.root/"windows-01.key").read_bytes(),(self.root/"windows-02.key").read_bytes())
        self.assertFalse(g.doctor(self.root,{**TAIL,"ip":"100.91.1.3"},FREE)["certificate_bind_matches"])
if __name__=="__main__":unittest.main()
