import json,tempfile,unittest
from pathlib import Path
from evolution_metrics import collect_metrics
class EvidenceTests(unittest.TestCase):
    def test_quality_dedup_validation(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"evolution-observations.json"
            row=dict(metric="lora-coder-v1.json",kind="llm_accuracy",baseline=3,candidate=5,total=10,sha256="a"*64)
            s=dict(schema=1,node="WINDOWS-01",observed_at="2026-12-18T00:00:00+00:00",quality=[row,dict(row,candidate=11)],compiler_passed=9,compiler_failed=0)
            p.write_text(json.dumps([s,s]))
            rows=collect_metrics(p.parent)
            self.assertEqual(len(rows),2);self.assertEqual(rows[0]["candidate"],50)
    def test_missing_and_untrusted(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"evolution-observations.json"
            self.assertEqual(collect_metrics(p.parent),[])
            p.write_text('[{"schema":1,"node":"unknown"}]')
            self.assertEqual(collect_metrics(p.parent),[])
