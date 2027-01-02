"""Public synthetic fixtures. No inference, real holdout, or network."""
import copy
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
import model_probe as probe
import ollama_residency as gpu
from probe_checkpoint import ProbeCheckpoint
from compare_reports import compare
from test_residency_contract import Wire, IDENT, PIN, SEED

COLD = {"models": []}
FULL = {"models": [{"name": "test", "model": "test", "digest": IDENT["model_revision"],
                   "size": 5000, "size_vram": 5000, "context_length": 1024}]}

def changed(**values):
    row = copy.deepcopy(FULL)
    row["models"][0].update(values)
    return row

BAD = [
    None, {}, {"models": None}, {"models": {}}, {"models": [None]},
    changed(digest="b"*64), changed(name="other"), changed(model="other"),
    changed(size_vram=0), changed(size_vram=4999), changed(size_vram=5001),
    changed(size=0, size_vram=0), changed(size=True, size_vram=True),
    changed(size_vram=5000.0), changed(context_length=2048),
    changed(context_length=None), changed(context_length=True),
    {"models": FULL["models"] * 2},
]

class SnapshotTests(unittest.TestCase):
    def test_bad_snapshot_matrix(self):
        for item in BAD:
            with self.subTest(item=item), self.assertRaises(ValueError):
                gpu.snapshot(item, "test", IDENT["model_revision"], 1024)
    def test_real_contract_examples(self):
        self.assertEqual(gpu.snapshot(COLD, "test", IDENT["model_revision"], 1024), ("cold", {}))
        self.assertEqual(gpu.snapshot(FULL, "test", IDENT["model_revision"], 1024),
            ("resident", {"resident_size_bytes":5000,"resident_vram_bytes":5000,"resident_context":1024}))

class StrictProbeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name)/"probe.db"
        self.wire = Wire()
        self.patcher = patch.object(probe.urllib.request, "build_opener", return_value=self.wire)
        self.patcher.start()
    def tearDown(self):
        self.patcher.stop()
        self.tmp.cleanup()
    def run_strict(self, sequence, path=None):
        it = iter(sequence)
        with ProbeCheckpoint(path or self.path, IDENT) as cp:
            return probe.run("http://127.0.0.1:12345","test","ollama",SEED,lambda:None,
                 checkpoint=cp,keep_alive_s=30,observe_processes=lambda:next(it))
    def count(self):
        with ProbeCheckpoint(self.path, IDENT) as cp:
            return cp.db.execute("select count(*) from cases").fetchone()[0]
    def test_full_path(self):
        report = self.run_strict([COLD]+[FULL]*47)
        self.assertEqual(report["correct"],24)
        self.assertEqual(report["comparison_settings"]["residency_contract"],gpu.CONTRACT)
        self.assertEqual(self.count(),24)
        self.assertTrue(all(x["resident_after"]=="resident" for x in report["rows"]))
        self.assertTrue(compare(report,report,expected_suite_sha256=PIN)["gpu_residency_samples_verified"])
    def test_first_post_cpu_offload_cannot_be_scored(self):
        with self.assertRaises(probe.ResidencyUnverified):
            self.run_strict([COLD, changed(size_vram=0)])
        self.assertEqual(len(self.wire.calls),1)
        self.assertEqual(self.count(),0)
    def test_final_post_disappears_cannot_be_scored(self):
        with self.assertRaises(probe.ResidencyUnverified):
            self.run_strict([COLD]+[FULL]*46+[COLD])
        self.assertEqual(len(self.wire.calls),24)
        self.assertEqual(self.count(),23)
    def test_bad_preflight_no_request(self):
        for i,bad in enumerate(BAD):
            with self.subTest(i=i), self.assertRaises(probe.ResidencyDeferred):
                self.run_strict([bad], Path(self.tmp.name)/f"bad-{i}.db")
        self.assertEqual(len(self.wire.calls),0)
    def test_bad_post_cannot_be_scored(self):
        for i,bad in enumerate(BAD):
            path=Path(self.tmp.name)/f"post-{i}.db"
            # Every mock case starts from the same fixture; no real scoring traffic.
            self.wire = Wire()
            self.patcher.stop()
            self.patcher = patch.object(probe.urllib.request,"build_opener",return_value=self.wire)
            self.patcher.start()
            with self.subTest(i=i), self.assertRaises(probe.ResidencyUnverified):
                self.run_strict([COLD,bad],path)
            with ProbeCheckpoint(path,IDENT) as cp:
                self.assertEqual(cp.db.execute("select count(*) from cases").fetchone()[0],0)
    def test_protocol_mixing_refused(self):
        with self.assertRaises(probe.ResidencyUnverified):
            self.run_strict([COLD, COLD])
        with ProbeCheckpoint(self.path,IDENT) as cp, self.assertRaises(ValueError):
            probe.run("http://127.0.0.1:12345","test","ollama",SEED,lambda:None,
                 checkpoint=cp,keep_alive_s=30,observe_residency=lambda:"cold")
    def test_tampered_checkpoint_evidence_rejected(self):
        with self.assertRaises(probe.ResidencyUnverified):
            self.run_strict([COLD,FULL,FULL,COLD])
        with ProbeCheckpoint(self.path,IDENT) as cp:
            import json
            data=json.loads(cp.db.execute("select row_json from cases").fetchone()[0])
            data["resident_vram_bytes"]=0
            cp.db.execute("update cases set row_json=?",(json.dumps(data),))
            cp.db.commit()
        with self.assertRaises(ValueError):
            self.run_strict([COLD])
    def test_report_tampering(self):
        report=self.run_strict([COLD]+[FULL]*47)
        for key,value in (("resident_after","cold"),("resident_vram_bytes",0),
                          ("resident_size_bytes",True),("resident_context",2048)):
            bad=copy.deepcopy(report)
            bad["rows"][-1][key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):
                compare(report,bad,expected_suite_sha256=PIN)

if __name__=="__main__":
    unittest.main()
