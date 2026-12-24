"""Public synthetic adversarial provenance: equal values do not imply equal JSON types."""
import json
import tempfile
import unittest
from pathlib import Path
from root_preflight import identify, FILES
from test_root_preflight import ROOT, HEAD, SCOPE, record, sha, write

# Every value below compares equal to the intended integer in Python.
COUNT_COERCIONS = (
    ("train", 80.0), ("train_presentations", 80.0),
    ("epochs", 1.0), ("epochs", True),
)
CASES = [(side, field, value, False) for side in ("root", "head")
         for field, value in COUNT_COERCIONS]
CASES += [("root", "train_shards", [1.0], False),
          ("root", "train_shards", [True], False),
          ("head", "train_shards", [2.0], False)]
CASES += [
    ("root_zero", "train_shards", [False], False),
    ("root_zero", "train_shards", [0.0], False),
    ("root", "train", "80", False), ("head", "epochs", "1", False),
    ("root", "train_shards", [1, 1], False),
    ("head", "train_presentations", 81, False),
    ("root", "train", 80, True), ("head", "epochs", 1, True),
    ("root_zero", "train_shards", [0], True),
    ("head", "train_shards", [2], True),
]

def make_types(runs, side, field, value):
    shard = 0 if side == "root_zero" else 1
    root = record(runs, ROOT, shard)
    if side != "head":
        root[field] = value
        write(runs / ROOT / "report.json", root)
    parent = {"run": ROOT, "report_sha256": sha(runs / ROOT / "report.json"),
              "artifacts": {f: sha(runs / ROOT / "adapter" / f) for f in FILES}}
    head = record(runs, HEAD, 2, parent)
    if side == "head":
        head[field] = value
        write(runs / HEAD / "report.json", head)
    return HEAD, sha(runs / HEAD / "report.json")

class TrainingTypes(unittest.TestCase):
    def test_exact_training_types(self):
        for side, field, value, expected in CASES:
            with self.subTest(side=side, field=field, value=repr(value)), tempfile.TemporaryDirectory() as d:
                runs = Path(d)
                run, pin = make_types(runs, side, field, value)
                result = identify(runs, run, pin, SCOPE)
                self.assertEqual(result["status"] == "verified_artifact_lineage", expected)
                if not expected:
                    self.assertEqual(result["reason"], "unsupported_training_scope")
                for flag in ("independence_verified", "model_evaluation", "training", "promoted"):
                    self.assertIs(result[flag], False)

if __name__ == "__main__":
    unittest.main()
