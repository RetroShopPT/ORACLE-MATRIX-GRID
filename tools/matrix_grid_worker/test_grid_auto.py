import contextlib, hashlib, subprocess, tempfile, threading, time, unittest, shutil
from pathlib import Path
import grid_auto as a
import grid_agent as g
class AutoTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.db=self.root/"q.db";self.c=a.connect(self.db);self.addCleanup(self.c.close)
        self.roles={"win":"windows_compute","linux":"linux_compute","pi":"pi_service","mac":"mac_mobile"}
        self.keys={n:bytes([i+1])*32 for i,n in enumerate(self.roles)}
        self.now=1000
    def req(self,node,action,payload,now=None):
        t=self.now if now is None else now
        return a.process(self.c,g.packet(self.keys[node],node,action,payload,t),self.keys,self.roles,t)
    def beat(self,n,now=None,ready=True):
        role=self.roles[n]
        kinds=["hash_probe"] if n=="pi" else ["hash_probe","olie_dataset_probe","compile_probe","inference_probe"]
        return self.req(n,"heartbeat",dict(platform=a.ROLES[role],ready=ready,kinds=kinds,power="ac" if n=="mac" else "not_observed",idle_seconds=600 if n=="mac" else None,free_gib=35),now)
    def job(self,k,**kwargs):return a.enqueue(self.c,k,now=self.now,**kwargs)
    def finish(self,n,j,now=None):
        return self.req(n,"finish",dict(id=j["id"],token=j["token"],result=dict(status="ok",digest=g.expected(j["kind"]),elapsed_ms=1)),now)
    def test_priority_and_pi(self):
        for n in self.roles:self.beat(n)
        self.job("hash_probe");self.assertIsNone(self.req("win","claim",{})["job"])
        j=self.req("pi","claim",{})["job"];self.assertEqual(j["kind"],"hash_probe")
        self.finish("pi",j)
        self.job("olie_dataset_probe");self.assertIsNone(self.req("linux","claim",{})["job"])
        self.assertIsNotNone(self.req("win","claim",{})["job"])
    def test_stale_and_fallback(self):
        self.beat("win");self.beat("linux",1041);self.job("olie_dataset_probe")
        self.assertIsNotNone(self.req("linux","claim",{},1041)["job"])
    def test_no_mac_implicit(self):
        self.beat("mac");self.job("olie_dataset_probe");self.assertIsNone(self.req("mac","claim",{})["job"])
        self.job("olie_dataset_probe",allow_mac=True);self.assertIsNotNone(self.req("mac","claim",{})["job"])
    def test_expiry_retry_fences_old_result(self):
        self.beat("win");self.job("olie_dataset_probe");j=self.req("win","claim",{})["job"]
        n=self.now+a.LEASE+1;self.beat("linux",n);k=self.req("linux","claim",{},n)["job"]
        self.assertEqual(j["id"],k["id"]);self.assertNotEqual(j["token"],k["token"])
        with self.assertRaises(g.Rejected):self.finish("win",j,n)
        self.assertEqual(self.finish("linux",k,n)["state"],"verified")
    def test_compile_quarantine(self):
        self.beat("linux");jid=self.job("compile_probe");j=self.req("linux","claim",{})["job"]
        n=self.now+a.LEASE+1;self.beat("win",n);self.assertIsNone(self.req("win","claim",{},n)["job"])
        self.assertEqual(self.c.execute("SELECT state FROM auto_jobs WHERE id=?",(jid,)).fetchone()[0],"quarantined")
    def test_duplicate_completion_and_claim(self):
        self.beat("win");self.job("olie_dataset_probe");self.job("olie_dataset_probe")
        j=self.req("win","claim",{})["job"];self.assertIsNone(self.req("win","claim",{})["job"])
        self.assertEqual(self.finish("win",j),self.finish("win",j))
    def test_idempotent_enqueue(self):
        key="a"*32;self.assertEqual(self.job("hash_probe",jid=key),self.job("hash_probe",jid=key))
        with self.assertRaises(g.Rejected):self.job("compile_probe",jid=key)
    def test_pi_rejects_heavy(self):
        with self.assertRaises(g.Rejected):self.req("pi","heartbeat",dict(platform="Linux",ready=True,kinds=["compile_probe"],power="not_observed",idle_seconds=None,free_gib=12))
    def test_no_arbitrary_work(self):
        with self.assertRaises(g.Rejected):self.job("shell")
        with self.assertRaises(g.Rejected):self.req("win","enqueue",{"kind":"hash_probe"})
    def test_replay_survives_reopen(self):
        msg=g.packet(self.keys["win"],"win","claim",{},self.now)
        a.process(self.c,msg,self.keys,self.roles,self.now)
        with contextlib.closing(a.connect(self.db)) as c:
            with self.assertRaises(g.Rejected):a.process(c,msg,self.keys,self.roles,self.now)
    def test_tls_loopback(self):
        if not shutil.which("openssl"):self.skipTest("openssl unavailable")
        cert=self.root/"cert.pem";key=self.root/"tls.pem"
        subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","1","-subj","/CN=localhost","-addext","subjectAltName=IP:127.0.0.1","-keyout",str(key),"-out",str(cert)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        a.enqueue(self.c,"hash_probe")
        srv=g.make_server("127.0.0.1",0,self.db,self.keys,cert,key,local=True,db_factory=a.connect,processor=lambda c,m,k:a.process(c,m,k,self.roles),allowed_nodes=set(self.roles))
        th=threading.Thread(target=srv.serve_forever,daemon=True);th.start()
        try:
            def snapshot(*_):return dict(platform="Linux",ready=True,kinds=["hash_probe"],power="not_observed",idle_seconds=None,free_gib=5)
            def run(kind,*_):return dict(status="ok",digest=g.expected(kind),elapsed_ms=1)
            r=a.worker_once("127.0.0.1",srv.server_port,cert,self.keys["pi"],"pi","pi_service",self.root,local=True,snapshot=snapshot,runner=run)
            self.assertEqual(r["state"],"verified")
        finally:srv.shutdown();srv.server_close();th.join(2)
