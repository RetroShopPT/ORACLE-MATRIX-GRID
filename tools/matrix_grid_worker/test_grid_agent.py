import os
import shutil
import ssl
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch
import grid_agent as g

class ProtocolTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.db=self.root/"q.db"
        self.c=g.connect(self.db);self.addCleanup(self.c.close)
        self.keys={"windows-01":b"a"*32,"windows-02":b"b"*32}
        self.now=1000
    def req(self,node,action,payload,now=None):
        n=self.now if now is None else now
        return g.packet(self.keys[node],node,action,payload,n)
    def process(self,msg,now=None):
        return g.process(self.c,msg,self.keys,self.now if now is None else now)
    def test_auth_and_digest(self):
        jid=g.enqueue(self.c,"windows-01","hash_probe",self.now)
        job=self.process(self.req("windows-01","claim",{}))["job"]
        self.assertEqual(job["id"],jid)
        res={"status":"ok","digest":g.expected("hash_probe"),"elapsed_ms":1}
        self.assertEqual(self.process(self.req("windows-01","finish",{"id":jid,"result":res}))["state"],"digest_verified")
    def test_replay_survives_reopen(self):
        message=self.req("windows-01","claim",{})
        self.process(message)
        other=g.connect(self.db)
        try:
            with self.assertRaises(g.Rejected):g.process(other,message,self.keys,self.now)
        finally:other.close()
    def test_tamper(self):
        m=self.req("windows-01","claim",{});m["payload"]={"command":"anything"}
        with self.assertRaises(g.Rejected):self.process(m)
    def test_wrong_key(self):
        with self.assertRaises(g.Rejected):self.process(g.packet(b"c"*32,"windows-01","claim",{},self.now))
    def test_expired_request(self):
        with self.assertRaises(g.Rejected):self.process(self.req("windows-01","claim",{},self.now-100))
    def test_one_lease_per_node(self):
        for k in ("hash_probe","olie_dataset_probe"):g.enqueue(self.c,"windows-01",k,self.now)
        self.assertIsNotNone(self.process(self.req("windows-01","claim",{}))["job"])
        self.assertIsNone(self.process(self.req("windows-01","claim",{}))["job"])
    def test_expiry_no_reexecute(self):
        jid=g.enqueue(self.c,"windows-01","hash_probe",self.now)
        self.process(self.req("windows-01","claim",{}))
        n=self.now+g.LEASE+1
        self.assertIsNone(self.process(self.req("windows-01","claim",{},n),n)["job"])
        self.assertEqual(self.c.execute("SELECT state FROM jobs WHERE id=?",(jid,)).fetchone()[0],"expired")
    def test_no_cross_node_completion(self):
        jid=g.enqueue(self.c,"windows-01","hash_probe",self.now)
        self.process(self.req("windows-01","claim",{}))
        res={"status":"ok","digest":g.expected("hash_probe"),"elapsed_ms":1}
        with self.assertRaises(g.Rejected):self.process(self.req("windows-02","finish",{"id":jid,"result":res}))
    def test_false_digest(self):
        jid=g.enqueue(self.c,"windows-01","hash_probe",self.now)
        self.process(self.req("windows-01","claim",{}))
        with self.assertRaises(g.Rejected):self.process(self.req("windows-01","finish",{"id":jid,"result":{"status":"ok","digest":"f"*64,"elapsed_ms":1}}))
    def test_unreviewed_task(self):
        with self.assertRaises(g.Rejected):g.enqueue(self.c,"windows-01","shell",self.now)
    def test_no_public_bind(self):
        for addr in ("0.0.0.0","192.168.1.1","8.8.8.8","127.0.0.1"):
            with self.assertRaises(g.Rejected):g.endpoint(addr)
    def test_resource_gate(self):
        self.assertEqual(g.run_probe("compile_probe",self.root,gate=lambda _:False)["status"],"blocked")
    def test_no_compiler(self):
        self.assertEqual(g.run_probe("compile_probe",self.root,gate=lambda _:True)["status"],"blocked")
    def test_compile_real_fixture(self):
        cc=shutil.which("cc")
        if not cc:self.skipTest("C compiler unavailable")
        result=g.run_probe("compile_probe",self.root,Path(cc),gate=lambda _:True)
        self.assertEqual(result["status"],"ok")
        self.assertRegex(result["digest"],g.HEX)
    def test_dataset_deterministic(self):
        a=g.run_probe("olie_dataset_probe",self.root,gate=lambda _:True)
        self.assertEqual(a["digest"],g.expected("olie_dataset_probe"))
    def test_duplicate_keys(self):
        with self.assertRaises(g.Rejected):g.decode(b'{"x":1,"x":2}')
    def test_coordinator_disk_gate(self):
        with patch("grid_agent.shutil.disk_usage",return_value=shutil._ntuple_diskusage(30*g.GIB,5*g.GIB,25*g.GIB)):
            with self.assertRaises(g.Rejected):g.open_db(self.db)
    def test_tls_loopback_roundtrip(self):
        if not shutil.which("openssl"):self.skipTest("openssl unavailable")
        cert=self.root/"cert.pem";key=self.root/"cert-key.pem"
        other=self.root/"unrelated-cert.pem";otherkey=self.root/"unrelated-key.pem"
        subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","1","-subj","/CN=localhost","-addext","subjectAltName=IP:127.0.0.1","-keyout",str(key),"-out",str(cert)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","1","-subj","/CN=unrelated","-keyout",str(otherkey),"-out",str(other)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        jid=g.enqueue(self.c,"windows-01","olie_dataset_probe")
        srv=g.make_server("127.0.0.1",0,self.db,self.keys,cert,key,local=True,db_factory=g.connect)
        thread=threading.Thread(target=srv.serve_forever,daemon=True);thread.start()
        try:
            with self.assertRaises(ssl.SSLCertVerificationError):
                g.send("127.0.0.1",srv.server_port,other,self.keys["windows-01"],"windows-01","claim",{},True)
            answer=g.worker_once("127.0.0.1",srv.server_port,cert,self.keys["windows-01"],"windows-01",self.root,local=True,gate=lambda _:True)
            self.assertEqual(answer["state"],"digest_verified")
            self.assertEqual(self.c.execute("SELECT state FROM jobs WHERE id=?",(jid,)).fetchone()[0],"digest_verified")
        finally:srv.shutdown();srv.server_close();thread.join(2)
if __name__=="__main__":unittest.main()
