import copy
import unittest
from validate_report import validate,TOOLS,EXEC

def fixture():
    return {"schema":"matrix-grid.node-audit.v1","collector":"windows-powershell-1.0.0","node":"Windows-01","observed_at":"2026-12-17T12:00:00+00:00",
            "os":{"family":"Windows","name":"Windows Server","version":"10.0","build":"12345","role":"server"},
            "cpu":{"architecture":"x86_64","models":["Synthetic Xeon"],"logical_cores":16,"physical_cores":8,"utilization_percent":25.0},
            "memory":{"total_bytes":64*1024**3,"available_bytes":32*1024**3},
            "storage":[{"alias":"disk-1","total_bytes":1000000000,"free_bytes":500000000}],
            "gpu":{"adapters":[],"nvidia":[],"note":"VRAM unknown"},
            "tools_on_path":{k:False for k in TOOLS},"observations":[],
            "execution":{k:False for k in EXEC}}

class TestReport(unittest.TestCase):
    def test_windows_fixture(self): self.assertEqual(validate(fixture())["node"],"Windows-01")
    def test_remote_execution_rejected(self):
        d=fixture();d["execution"]["remote_execution"]=True
        with self.assertRaises(ValueError): validate(d)
    def test_unexpected_identity_field_rejected(self):
        d=fixture();d["hostname"]="unexpected"
        with self.assertRaises(ValueError): validate(d)
    def test_invalid_disk_alias_rejected(self):
        d=fixture();d["storage"][0]["alias"]="/private"
        with self.assertRaises(ValueError): validate(d)
    def test_negative_memory_rejected(self):
        d=fixture();d["memory"]["total_bytes"]=-1
        with self.assertRaises(ValueError): validate(d)
    def test_invalid_boolean_rejected(self):
        d=fixture();d["tools_on_path"]["git"]=1
        with self.assertRaises(ValueError): validate(d)
if __name__=="__main__":unittest.main()
