"""Public synthetic CLI witnesses, no real model reports or holdout."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from test_comparison_contract import fixture, TEST_PIN

SCRIPT = Path(__file__).with_name("compare_reports.py")


def mutations(raw):
    """Preserve the accepted last value so ordinary json.loads hides the error."""
    return {
        "aggregate": raw.replace('"correct": 1, "complete":', '"correct": 999, "correct": 1, "complete":', 1),
        "same_value": raw.replace('"total": 24', '"total": 24, "total": 24', 1),
        "identity": raw.replace('"engine_revision": "engine-v1"', '"engine_revision": "unverified", "engine_revision": "engine-v1"', 1),
        "settings": raw.replace('"temperature": 0', '"temperature": 1, "temperature": 0', 1),
        "row_score": raw.replace('"completed": true', '"completed": false, "completed": true', 1),
        "row_timing": raw.replace('"ttft_ms": ', '"ttft_ms": -1, "ttft_ms": ', 1),
        "escaped_key": raw.replace('"sessions": 1', '"\\u0073essions": 2, "sessions": 1', 1),
        "nan": raw[:-1] + ', "optional_diagnostic": NaN}',
        "infinity": raw[:-1] + ', "optional_diagnostic": Infinity}',
        "negative_infinity": raw[:-1] + ', "optional_diagnostic": -Infinity}',
    }


def invoke(left, right, legacy=False):
    mode = ["--legacy-unverified"] if legacy else ["--expected-suite-sha256", TEST_PIN]
    return subprocess.run([sys.executable, "-B", str(SCRIPT), str(left), str(right), *mode],
                          capture_output=True, text=True, timeout=10)


class ReportJSONIngressTests(unittest.TestCase):
    def test_ambiguous_documents_rejected_on_both_sides_and_modes(self):
        a,b = (json.dumps(x, ensure_ascii=False) for x in fixture())
        with tempfile.TemporaryDirectory() as d:
            left,right = Path(d)/"a.json",Path(d)/"b.json"
            for side, raw in (("baseline",a),("candidate",b)):
                for name,invalid in mutations(raw).items():
                    self.assertNotEqual(raw, invalid, name)
                    for legacy in (False,True):
                        with self.subTest(side=side, mutation=name, legacy=legacy):
                            left.write_text(invalid if side=="baseline" else a, encoding="utf-8")
                            right.write_text(invalid if side=="candidate" else b, encoding="utf-8")
                            result=invoke(left,right,legacy)
                            self.assertNotEqual(result.returncode,0)
                            self.assertEqual(result.stdout.strip(),"")

    def test_valid_documents_keep_identical_comparison(self):
        a,b=fixture()
        # Unicode metadata is not interpreted as a score; valid JSON remains valid.
        a["optional_diagnostic"]=b["optional_diagnostic"]="síntese"
        with tempfile.TemporaryDirectory() as d:
            left,right=Path(d)/"a.json",Path(d)/"b.json"
            left.write_text(json.dumps(a,ensure_ascii=False),encoding="utf-8")
            right.write_text(json.dumps(b,ensure_ascii=False),encoding="utf-8")
            for legacy in (False,True):
                with self.subTest(legacy=legacy):
                    result=invoke(left,right,legacy)
                    self.assertEqual(result.returncode,0,result.stderr)
                    report=json.loads(result.stdout)
                    self.assertEqual((report["cases"],report["gains"],report["regressions"]),(24,1,1))
                    self.assertEqual(report["comparison_verified"],not legacy)
                    self.assertEqual(report["paired_total"]["pairs"],0 if legacy else 24)

if __name__=="__main__":
    unittest.main()
