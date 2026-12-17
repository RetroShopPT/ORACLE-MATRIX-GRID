import unittest
from datetime import datetime,timezone
from windows_audit import assemble,parse_nvidia,clean
from validate_report import TOOLS
from node_intake import intake
import tempfile,json
from pathlib import Path
NOW=datetime(2026,12,17,13,tzinfo=timezone.utc)
def report(label="Windows-01"):
    return assemble(label,{"family":"Windows","name":"Server","version":"10","build":"1","role":"server"},
      {"architecture":"x86_64","models":["Synthetic"],"logical_cores":8,"physical_cores":None,"utilization_percent":None},
      {"total_bytes":64*1024**3,"available_bytes":32*1024**3},[{"alias":"disk-1","total_bytes":100*1024**3,"free_bytes":50*1024**3}],
      parse_nvidia("Test NVIDIA, 8192, 123.45"),{k:False for k in TOOLS},True,NOW)
class TestWindowsAudit(unittest.TestCase):
    def test_ingest(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"r.json";p.write_text(json.dumps(report()))
            r=intake([p],NOW)
            self.assertEqual(r["nodes"][0]["nvidia_max_vram_bytes_reported"],8192*1024**2)
            self.assertEqual(r["authorized_nodes"],[])
    def test_no_network(self):
        self.assertFalse(any(report()["execution"].values()))
    def test_bad_alias(self):
        with self.assertRaises(ValueError):report("bad label")
    def test_nvidia_bad_rows(self):
        self.assertEqual(parse_nvidia("GPU, N/A, 123\nbad\nGPU, -1, 123"),[])
    def test_nvidia_quoted(self):
        self.assertEqual(parse_nvidia('"Model, Test", 4096, 12')[0]["model"],"Model, Test")
    def test_clean(self):
        self.assertEqual(clean("X\x00X\n"),"XX")
if __name__=="__main__":unittest.main()
