"""Public synthetic adversarial tests: a byte pin is not a unique JSON meaning."""
import json
import tempfile
import unittest
from pathlib import Path
from root_preflight import identify, FILES
from test_root_preflight import ROOT, HEAD, SCOPE, record, sha

# Prefix an alternative member immediately before its existing member.
# The standard decoder retains the latter and the old preflight accepted it.
CASES = (
    ("root_priors", "root", '"prior_experimental": false', '"prior_experimental": true, ', False),
    ("root_mode", "root", '"mode": "fresh"', '"mode": "inherited", ', False),
    ("root_parent", "root", '"parent": null', '"parent": {}, ', False),
    ("root_promoted", "root", '"promoted": false', '"promoted": true, ', False),
    ("root_same_member", "root", '"epochs": 1', '"epochs": 1, ', False),
    ("root_escaped_name", "root", '"prior_experimental": false', r'"prior_experim\u0065ntal": true, ', False),
    ("root_split", "root", '"train": "' + "b"*64 + '"', '"train": "' + "d"*64 + '", ', False),
    ("head_mode", "head", '"mode": "inherited"', '"mode": "fresh", ', False),
    ("head_parent_run", "head", '"run": "' + ROOT + '"', '"run": "continuous-999999", ', False),
    ("head_parent_digest", "head", '"report_sha256": ', '"report_sha256": "' + "0"*64 + '", ', False),
    ("head_saved", "head", '"adapter_saved": true', '"adapter_saved": false, ', False),
    ("head_identical", "head", '"accepted_experimental": true', '"accepted_experimental": true, ', False),
    ("valid_chain", "head", None, None, True),
    ("valid_fresh", "root", None, None, True),
    ("valid_nested_same_name", "head", None, None, True),
    ("valid_reformatted", "head", None, None, True),
)

def alter(path, needle, prefix):
    raw = path.read_text(encoding="utf-8")
    assert raw.count(needle) == 1, (needle, raw.count(needle))
    path.write_text(raw.replace(needle, prefix + needle, 1), encoding="utf-8")

def make_case(runs, case):
    name, side, needle, prefix, _ = case
    root = record(runs, ROOT, 1)
    root_report = runs / ROOT / "report.json"
    if side == "root" and needle:
        alter(root_report, needle, prefix)
    if name == "valid_fresh":
        return ROOT, sha(root_report)
    parent = {"run": ROOT, "report_sha256": sha(root_report),
              "artifacts": {f: sha(runs / ROOT / "adapter" / f) for f in FILES}}
    head = record(runs, HEAD, 2, parent)
    head_report = runs / HEAD / "report.json"
    if side == "head" and needle:
        alter(head_report, needle, prefix)
    if name == "valid_nested_same_name":
        # Identical member names in separate objects are allowed.
        head["metadata"] = {"mode": "synthetic", "inner": {"mode": "another"}}
        head_report.write_text(json.dumps(head, sort_keys=True), encoding="utf-8")
    if name == "valid_reformatted":
        head_report.write_text(json.dumps(head, indent=2, ensure_ascii=False), encoding="utf-8")
    return HEAD, sha(head_report)

class DuplicateKeys(unittest.TestCase):
    def test_pinned_duplicate_members(self):
        for case in CASES:
            with self.subTest(case=case[0]), tempfile.TemporaryDirectory() as d:
                runs = Path(d)
                run, pin = make_case(runs, case)
                before = {p.relative_to(runs): sha(p) for p in runs.rglob("*") if p.is_file()}
                got = identify(runs, run, pin, SCOPE)
                self.assertEqual(got["status"] == "verified_artifact_lineage", case[-1])
                if not case[-1]:
                    self.assertEqual(got["reason"], "duplicate_json_member")
                for flag in ("independence_verified", "model_evaluation", "training", "promoted"):
                    self.assertIs(got[flag], False)
                self.assertEqual(before, {p.relative_to(runs): sha(p) for p in runs.rglob("*") if p.is_file()})

if __name__ == "__main__":
    unittest.main()
