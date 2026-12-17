import json
import tempfile
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
from node_intake import intake
from validate_report import TOOLS, EXEC
NOW = datetime(2026, 12, 17, 12, tzinfo=timezone.utc)

def fixture(label="Windows-01"):
    return {"schema":"matrix-grid.node-audit.v1","collector":"windows-powershell-1.0.0",
            "node":label,"observed_at":NOW.isoformat(),
            "os":{"family":"Windows","name":"Server","version":"10","build":"1","role":"server"},
            "cpu":{"architecture":"x86_64","models":["Synthetic"],"logical_cores":16,"physical_cores":8,"utilization_percent":20},
            "memory":{"total_bytes":64*1024**3,"available_bytes":32*1024**3},
            "storage":[{"alias":"disk-1","total_bytes":100*1024**3,"free_bytes":50*1024**3}],
            "gpu":{"adapters":[],"nvidia":[],"note":"Synthetic"},
            "tools_on_path":{k:k=="python" for k in TOOLS},"observations":[],
            "execution":{k:False for k in EXEC}}

class IntakeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)
    def write(self,d,name="report"):
        p=self.root/(name+".json");p.write_text(json.dumps(d));return p
    def test_empty(self):
        self.assertEqual(len(intake([],NOW)["awaiting_reports"]),3)
    def test_valid(self):
        r=intake([self.write(fixture())],NOW)
        self.assertEqual(r["nodes"][0]["node"],"windows-01")
        self.assertEqual(r["nodes"][0]["candidate_validation_probes"],["python_runtime_probe"])
        self.assertFalse(r["nodes"][0]["execution_enabled"])
        self.assertFalse(r["network_enabled"])
        self.assertEqual(r["authorized_nodes"],[])
    def test_duplicate(self):
        with self.assertRaises(ValueError): intake([self.write(fixture()),self.write(fixture("windows-01"),"b")],NOW)
    def test_unknown_node(self):
        with self.assertRaises(ValueError): intake([self.write(fixture("Unknown"))],NOW)
    def test_wrong_os(self):
        d=fixture("Linux-01")
        with self.assertRaises(ValueError): intake([self.write(d)],NOW)
    def test_stale(self):
        d=fixture();d["observed_at"]=(NOW-timedelta(days=3)).isoformat()
        with self.assertRaises(ValueError): intake([self.write(d)],NOW)
    def test_future(self):
        d=fixture();d["observed_at"]=(NOW+timedelta(hours=1)).isoformat()
        with self.assertRaises(ValueError): intake([self.write(d)],NOW)
    def test_impossible_storage(self):
        d=fixture();d["storage"][0]["free_bytes"]=10**15
        with self.assertRaises(ValueError): intake([self.write(d)],NOW)
    def test_forged_authorization(self):
        d=fixture();d["execution"]["remote_execution"]=True
        with self.assertRaises(ValueError): intake([self.write(d)],NOW)
    def test_no_untrusted_strings_in_summary(self):
        d=fixture();d["cpu"]["models"]=["malicious instruction"]
        self.assertNotIn("malicious instruction",json.dumps(intake([self.write(d)],NOW)))
    def test_low_disk(self):
        d=fixture();d["storage"][0]["free_bytes"]=25*1024**3
        self.assertFalse(intake([self.write(d)],NOW)["nodes"][0]["storage_25gib_headroom_reported"])

if __name__ == "__main__": unittest.main()
