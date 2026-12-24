"""Synthetic transport and report fixtures, no network/model requests."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import model_probe as probe
from probe_checkpoint import ProbeCheckpoint
from compare_reports import compare
from test_resumable_probe import MockOllama, pause_after, Pause
from test_comparison_contract import fixture

SEED=103
PIN=probe.fingerprint(probe.cases(SEED))
IDENT=dict(node="fixture",engine_revision="fixture",model_revision="a"*64,
           device="fixture",execution_config="fixed")

class Wire(MockOllama):
    def __init__(self):
        super().__init__(probe.cases(SEED))
        self.payloads=[]
    def open(self, request, timeout):
        self.payloads.append(json.loads(request.data))
        return super().open(request,timeout)

class ResidencyTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=Path(self.temp.name)/"probe.sqlite3"
        self.wire=Wire()
        self.patcher=patch.object(probe.urllib.request,"build_opener",return_value=self.wire)
        self.patcher.start()
    def tearDown(self):
        self.patcher.stop()
        self.temp.cleanup()
    def run_probe(self, observations, *, ttl=30, guard=lambda:None, path=None):
        it=iter(observations)
        with ProbeCheckpoint(path or self.path,IDENT) as cp:
            return probe.run("http://127.0.0.1:12345","test","ollama",SEED,guard,
                  checkpoint=cp,keep_alive_s=ttl,observe_residency=lambda:next(it))
    def test_explicit_wire_and_report(self):
        a=self.run_probe(["cold"]+["resident"]*23)
        self.assertEqual(len(self.wire.calls),24)
        self.assertTrue(all(x["keep_alive"]==30 for x in self.wire.payloads))
        self.assertEqual(a["comparison_settings"]["keep_alive_s"],30)
        self.assertEqual([x["resident_before"] for x in a["rows"]],["cold"]+["resident"]*23)
        self.assertTrue(compare(a,a,expected_suite_sha256=PIN)["residency_contract_verified"])
    def test_loss_before_second_case(self):
        with self.assertRaises(probe.ResidencyDeferred):
            self.run_probe(["cold","cold"])
        self.assertEqual(len(self.wire.calls),1)
        with ProbeCheckpoint(self.path,IDENT) as cp:
            self.assertEqual(cp.db.execute("select count(*) from cases").fetchone()[0],1)
        a=self.run_probe(["cold"]+["resident"]*22)
        self.assertEqual(len(self.wire.calls),24)
        self.assertEqual(len(set(self.wire.calls)),24)
        self.assertEqual(a["sessions"],2)
        self.assertFalse(a["timing_comparable"])
        self.assertEqual(a["correct"],24)
        self.assertEqual(compare(a,a,expected_suite_sha256=PIN)["paired_total"]["pairs"],0)
    def test_first_resident_rejected(self):
        with self.assertRaises(probe.ResidencyDeferred):
            self.run_probe(["resident"])
        self.assertEqual(len(self.wire.calls),0)
    def test_unavailable_observation(self):
        with self.assertRaises(probe.ResidencyDeferred):
            self.run_probe([None])
        self.assertEqual(len(self.wire.calls),0)
    def test_keep_alive_bounds_and_type(self):
        for ttl in (0,-1,61,True,"30",1.5):
            with self.subTest(ttl=ttl), self.assertRaises(ValueError):
                self.run_probe([],ttl=ttl)
        self.assertEqual(len(self.wire.calls),0)
    def test_requires_lease_guard_checkpoint_and_observer(self):
        for opts in (dict(keep_alive_s=30,observe_residency=lambda:"cold"), dict(keep_alive_s=30)):
            with self.assertRaises(ValueError):
                probe.run("http://localhost","test","ollama",SEED,**opts)
        self.assertEqual(len(self.wire.calls),0)
    def test_changed_ttl_rejects_resume(self):
        with self.assertRaises(Pause):
            self.run_probe(["cold"],guard=pause_after(1))
        with self.assertRaises(ValueError):self.run_probe(["cold"],ttl=20)
        self.assertEqual(len(self.wire.calls),1)
    def test_legacy_checkpoint_cannot_mix_protocols(self):
        with ProbeCheckpoint(self.path,IDENT) as cp:
            with self.assertRaises(Pause):
                probe.run("http://127.0.0.1:12345","test","ollama",SEED,pause_after(1),checkpoint=cp)
        with self.assertRaises(ValueError):self.run_probe(["cold"])
        self.assertEqual(len(self.wire.calls),1)
    def test_tampered_checkpoint_residency_rejected_before_network(self):
        with self.assertRaises(Pause):self.run_probe(["cold"],guard=pause_after(1))
        with ProbeCheckpoint(self.path,IDENT) as cp:
            row=json.loads(cp.db.execute("select row_json from cases").fetchone()[0])
            row["resident_before"]="resident"
            with cp.db:cp.db.execute("update cases set row_json=?",(json.dumps(row),))
        with self.assertRaises(ValueError):self.run_probe(["cold"])
        self.assertEqual(len(self.wire.calls),1)
    def test_guard_defer_precedes_observer(self):
        with self.assertRaises(Pause):
            self.run_probe([],guard=pause_after(0))
        self.assertEqual(len(self.wire.calls),0)

class ReportTest(unittest.TestCase):
    def setUp(self):
        self.a,self.b=fixture()
        for x in (self.a,self.b):
            x["comparison_settings"].update(keep_alive_s=30,residency_contract="cold_then_resident")
            for i,row in enumerate(x["rows"]):row["resident_before"]="cold" if i==0 else "resident"
        self.pin=probe.fingerprint(probe.cases(self.a["seed"]))
    def test_bad_contracts(self):
        for change in (
                lambda x:x["comparison_settings"].update(keep_alive_s=20),
                lambda x:x["comparison_settings"].update(keep_alive_s=True),
                lambda x:x["comparison_settings"].update(residency_contract="unknown"),
                lambda x:x["comparison_settings"].pop("keep_alive_s"),
                lambda x:x["rows"][1].update(resident_before="cold"),
                lambda x:x["rows"][0].update(resident_before="resident"),
                lambda x:x["rows"][1].pop("resident_before"),
                lambda x:x["rows"].reverse()):
            y=copy.deepcopy(self.b);change(y)
            with self.assertRaises(ValueError):compare(self.a,y,expected_suite_sha256=self.pin)
    def test_legacy_not_ranked_as_residency_verified(self):
        a,b=fixture()
        self.assertFalse(compare(a,b,expected_suite_sha256=self.pin)["residency_contract_verified"])
        with self.assertRaises(ValueError):compare(a,self.b,expected_suite_sha256=self.pin)
    def test_matched_residency_single_session(self):
        result=compare(self.a,self.b,expected_suite_sha256=self.pin)
        self.assertTrue(result["residency_contract_verified"])
        self.assertEqual(result["paired_total"]["pairs"],24)
    def test_guarded_resumed_no_paired_latency(self):
        self.b.update(sessions=2,timing_comparable=False)
        self.b["rows"][7]["resident_before"]="cold"
        result=compare(self.a,self.b,expected_suite_sha256=self.pin)
        self.assertTrue(result["residency_contract_verified"])
        self.assertFalse(result["timing_comparable"])
        self.assertEqual(result["paired_total"]["pairs"],0)
if __name__=="__main__":unittest.main()
