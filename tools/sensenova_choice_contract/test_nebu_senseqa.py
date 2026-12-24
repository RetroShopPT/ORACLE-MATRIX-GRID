import json
from pathlib import Path
import tempfile
import unittest
from nebu_senseqa import CASES, FLAG, dispatch, deterministic, fixture, enabled, request_bytes

def result(choice="left", probs=None):
    if probs is None:
        probs = {k: (.9 if k == choice else .05) for k in ("left","middle","right")}
    confidence = max(0, (max(probs.values()) - 1/3)/(1-1/3))
    answer = {"model":"SenseNova-Decision","answers":{"position":{"type":"choice",
              "choice":choice,"probabilities":probs,"confidence":confidence}},
              "usage":{"input_tokens":123,"output_tokens":1}}
    return {"status":"completed","lease_completed":True,"raw":json.dumps(answer).encode()}

class TestIntegration(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.flag = Path(self.temp.name) / "flag.json"
        self.flag.write_text(json.dumps(FLAG))
    def no_call(self, *_):
        self.fail("unexpected native invocation")
    def test_normal_request_falls_through(self):
        self.assertIsNone(dispatch("Quanto e 2+2?", self.flag, self.no_call))
    def test_unknown_fixture_does_not_forward(self):
        for q in ("/senseqa", "/senseqa ../../private", "/senseqa red-left extra"):
            self.assertEqual(dispatch(q,self.flag,self.no_call)["status"],"invalid_fixture")
    def test_strict_scope(self):
        for name,expected in zip(CASES,("left","middle","right")):
            rgb = fixture(name)
            self.assertEqual(deterministic(rgb),expected)
            self.assertIn(b"data:image/png;base64,",request_bytes(rgb))
            a=dispatch("/senseqa "+name,self.flag,lambda _:result(expected))
            self.assertTrue(a["native_selected"])
            self.assertFalse(a["action_executed"])
    def test_disabled_and_bad_flag(self):
        for raw in ('{}','{"schema":true,"enabled":true,"scope":"synthetic_qa_only"}',
                    '{"schema":1,"enabled":false,"scope":"synthetic_qa_only"}',
                    '{"schema":1,"enabled":true,"enabled":true,"scope":"synthetic_qa_only"}'):
            self.flag.write_text(raw)
            self.assertFalse(enabled(self.flag))
            self.assertEqual(dispatch("/senseqa red-left",self.flag,self.no_call)["reason"],"feature_disabled")
        self.flag.unlink()
        self.assertFalse(enabled(self.flag))
    def test_wrong_semantics_and_tie(self):
        for x in (result("right"),result("left",{"left":.5,"middle":.5,"right":0})):
            a=dispatch("/senseqa red-left",self.flag,lambda _:x)
            self.assertEqual(a["answer"],"left")
            self.assertEqual(a["reason"],"abstained_or_disagreed")
            self.assertFalse(a["native_selected"])
    def test_malformed_and_duplicate_json(self):
        for raw in (b"{}",b'{"model":"x","model":"y"}',b"x"*16385):
            a=dispatch("/senseqa red-left",self.flag,lambda _:{"status":"completed","lease_completed":True,"raw":raw})
            self.assertEqual(a["reason"],"invalid_native_json")
    def test_lease_failure_and_timeout(self):
        for status in ("deferred","timeout","runtime_failed","integrity_failed"):
            a=dispatch("/senseqa red-left",self.flag,lambda _:{"status":status,"lease_completed":False})
            self.assertEqual(a["reason"],status)
            self.assertFalse(a["native_selected"])
        a=dispatch("/senseqa red-left",self.flag,lambda _:{"status":"completed","lease_completed":False})
        self.assertFalse(a["native_selected"])
    def test_native_exception(self):
        def fail(_):raise OSError()
        self.assertEqual(dispatch("/senseqa red-left",self.flag,fail)["reason"],"native_unavailable")
    def test_no_private_payload(self):
        captured=[]
        dispatch("/senseqa red-left",self.flag,lambda raw:(captured.append(raw) or result()))
        d=json.loads(captured[0]);self.assertEqual(set(d),{"state","images","questions"})
        self.assertNotIn("red-left",captured[0].decode())
if __name__=="__main__":
    unittest.main()
