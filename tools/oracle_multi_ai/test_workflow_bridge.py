import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import workflow_bridge as w
import mcp_server as m
import coordinator as c

REPORT={"grid":{"status":"operational","fresh":True},"queue":{"counts":[{"node":"private","state":"done","count":2}]},"local_router":{"status":"ready","installed_models":7},"cloud":{"meta":{"key_present":True,"model_configured":False}}}
class Tests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=Path(self.temp.name)/"q.db"
        self.disk=patch.object(w.shutil,"disk_usage",return_value=type("D",(),{"free":c.FLOOR+1})())
        self.disk.start()
    def tearDown(self):
        self.disk.stop();self.temp.cleanup()
    def test_submit_drain(self):
        a=w.submit("request-1","grid_status",self.path)
        self.assertEqual(a["state"],"queued")
        self.assertEqual(a,w.submit("request-1","grid_status",self.path))
        self.assertEqual(w.drain(REPORT,self.path),["request-1"])
        r=w.get_task("request-1",self.path)
        self.assertEqual(r["state"],"completed");self.assertNotIn("private",str(r))
        self.assertFalse(r["result"]["cloud_calls"])
        self.assertEqual(w.drain(REPORT,self.path),[])
    def test_review_only(self):
        self.assertEqual(w.submit("needs-review","llapi_candidate_plan",self.path)["state"],"review_required")
        self.assertEqual(w.drain(REPORT,self.path),[])
        self.assertFalse(w.plan("llapi_candidate_plan")["executed"])
    def test_conflict(self):
        w.submit("same","grid_status",self.path)
        with self.assertRaises(ValueError):w.submit("same","provider_readiness",self.path)
    def test_reject_arbitrary(self):
        with self.assertRaises(ValueError):w.submit("q","shell",self.path)
    def test_drain_bound(self):
        for i in range(5):w.submit("x"+str(i),"provider_readiness",self.path)
        self.assertEqual(len(w.drain(REPORT,self.path)),3)
    def test_creative(self):
        r=w.creative_brief("image","Original product concept",True)
        self.assertEqual(r["status"],"manual_handoff");self.assertFalse(r["uploaded"])
        with self.assertRaises(ValueError):w.creative_brief("voiceover","Voice",True,False)
        with self.assertRaises(ValueError):w.creative_brief("image","Private",False)
    def test_mcp_handshake_and_tools(self):
        session=m.Session()
        init=session.handle({"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25"}})
        self.assertEqual(init["result"]["protocolVersion"],"2025-11-25")
        self.assertIsNone(session.handle({"jsonrpc":"2.0","method":"notifications/initialized"}))
        tools=session.handle({"jsonrpc":"2.0","id":2,"method":"tools/list"})
        self.assertEqual(len(tools["result"]["tools"]),6)
        with patch.object(c,"status",return_value=REPORT):
            out=session.handle({"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"oracle_status","arguments":{}}})
        self.assertFalse(out["result"]["isError"])
        self.assertFalse(json.loads(out["result"]["content"][0]["text"])["cloud_calls"])
    def test_mcp_no_shell(self):
        s=m.Session();s.initialized=s.ready=True
        r=s.handle({"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"oracle_queue_task","arguments":{"request_id":"r","kind":"shell"}}})
        self.assertTrue(r["result"]["isError"])
    def test_no_read_creates_db(self):
        self.assertIsNone(w.get_task("not-present",self.path));self.assertFalse(self.path.exists())
if __name__=="__main__":unittest.main()
