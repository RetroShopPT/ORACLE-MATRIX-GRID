import datetime as dt
import io
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
import urllib.error
from unittest.mock import patch
import coordinator as c

def fake(path,payload=None):
    if path=="/health":
        return {"status":"ready","models":[{"name":"fake"}],"roles":{"coding":"fake"},"production_dispatch":False}
    if path=="/v1/chat":
        return {"status":"completed","model":"fake","text":"4"}
    raise AssertionError(path)

class Tests(unittest.TestCase):
    def test_local_gate(self):
        with self.assertRaises(ValueError): c.local_proposal("2+2",send=self.forbidden)
    def test_local_response(self):
        r=c.local_proposal("2+2",allow_local=True,send=fake)
        self.assertEqual(r["answer"],"4"); self.assertFalse(r["verified"])
    def test_local_cap(self):
        with self.assertRaises(ValueError): c.local_proposal("x",max_tokens=129,allow_local=True,send=self.forbidden)
    def test_local_refusal(self):
        def blocked(*args): raise urllib.error.HTTPError("http://127.0.0.1",503,"blocked",{},io.BytesIO(b"private"))
        r=c.local_proposal("2+2",allow_local=True,send=blocked)
        self.assertEqual(r["status"],"deferred");self.assertNotIn("private",str(r))
    def test_read_only_health_queue(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            (root/"health.json").write_text(json.dumps({"timestamp_utc":dt.datetime.now(dt.timezone.utc).isoformat(),"status":"operational"}))
            with sqlite3.connect(root/"queue.sqlite3") as db:
                db.execute("CREATE TABLE jobs (node TEXT,state TEXT)")
                db.execute("INSERT INTO jobs VALUES ('fixture','done')")
            db.close()
            before=(root/"queue.sqlite3").read_bytes()
            r=c.status(root,send=fake)
            self.assertTrue(r["grid"]["fresh"]);self.assertEqual(r["queue"]["counts"][0]["count"],1)
            self.assertEqual(r["local_router"]["installed_models"],1)
            self.assertEqual(before,(root/"queue.sqlite3").read_bytes())
            with patch.object(c.shutil,"disk_usage",return_value=type("D",(),{"free":c.FLOOR+1})()):
                c.tick(root,root,send=fake)
            self.assertTrue((root/"latest-status.json").is_file())
            self.assertEqual(before,(root/"queue.sqlite3").read_bytes())
    def test_missing_grid_does_not_create_db(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp); self.assertEqual(c.queue_summary(root)["status"],"unavailable")
            self.assertFalse((root/"queue.sqlite3").exists())
    def test_disk_floor(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.object(c.shutil,"disk_usage",return_value=type("D",(),{"free":0})()):
                with self.assertRaises(RuntimeError): c.tick(Path(temp),Path(temp),send=self.forbidden)
    def test_hybrid_gate_blocks_all(self):
        with self.assertRaises(ValueError):
            c.hybrid("2+2",["meta"],allow_local=True,local_send=self.forbidden,cloud_send=self.forbidden)
    def test_hybrid_independent_proposals(self):
        env={"MODEL_API_KEY":"fixture-key","ORACLE_META_MODEL":"fixture"}
        def cloud(url,headers,body):
            self.assertNotIn("fake",str(body))
            return {"choices":[{"finish_reason":"stop","message":{"content":"4"}}]}
        result=c.hybrid("2+2",["meta"],allow_local=True,allow_cloud=True,reviewed_public=True,
                        env=env,local_send=fake,cloud_send=cloud)
        self.assertEqual(len(result["proposals"]),2);self.assertFalse(result["verified"])
    def forbidden(self,*args): self.fail("unexpected call")
if __name__=="__main__": unittest.main()
