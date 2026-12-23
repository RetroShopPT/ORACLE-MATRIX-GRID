"""Public synthetic tests for the same check/repair path, never real datasets."""
import json
import re
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

import evolution
import remediation

DOMAINS = ("arm64", "m68k")
SEED = 173
MASK = (1 << 32) - 1


def generate(domain, seed):
    reg = "W" if domain == "arm64" else "D"
    op = "add w0,w0,w1" if reg == "W" else "ADD.L D1,D0"
    rows = []
    for i in range(30):
        x, y = (seed * 65537 + i * 19) & MASK, (i * 13 + 1) & MASK
        rows.append(dict(prompt=f"{reg}0={x}, {reg}1={y}. {op}. Unsigned {reg}0?",
                         answer=str((x + y) & MASK), operand_bits=32))
    return rows


def trace(prompt):
    m = re.fullmatch(r"[WD]0=([0-9]+), [WD]1=([0-9]+)\. .+\. Unsigned [WD]0\?", prompt)
    if not m:
        return None
    return {"answer": str(sum(map(int, m.groups())) % (2 ** 32))}


def fixture(domain, case):
    p = dict(domain=domain, practice_only=True, source_scope="synthetic", seed=SEED,
             rows=generate(domain, SEED))
    if case == "missing_domain":
        del p["domain"]
    elif case == "missing_seed":
        del p["seed"]
    elif case == "wrong_seed":
        p["seed"] += 1
    elif case == "bool_seed":
        p["seed"] = True
    elif case == "float_bits":
        p["rows"][0]["operand_bits"] = 32.0
        p["rows"][0]["answer"] = "bad"
    elif case == "wrong_bits":
        p["rows"][0]["operand_bits"] = 16
    elif case == "extra_row_field":
        p["rows"][0]["unexpected"] = "synthetic"
    elif case == "wrong_prompt":
        p["rows"][0] = generate(domain, SEED+1)[0]
    elif case == "bad_label":
        p["rows"][0]["answer"] = "bad"
    elif case == "numeric_label":
        p["rows"][0]["answer"] = int(p["rows"][0]["answer"])
    elif case == "nonfinite_metadata":
        p["extra"] = float("nan")
        p["rows"][0]["answer"] = "bad"
    elif case == "nonfinite_exponent":
        p["extra"] = 1.0
        p["rows"][0]["answer"] = "bad"
    elif case in ("duplicate_domain", "duplicate_prompt"):
        p["rows"][0]["answer"] = "bad"
    raw = json.dumps(p, separators=(",", ":")).encode()
    if case == "nonfinite_exponent":
        raw = raw.replace(b'"extra":1.0', b'"extra":1e9999')
    if case == "duplicate_domain":
        raw = raw.replace(b'{"domain":', b'{"domain":"unverified","domain":', 1)
    if case == "duplicate_prompt":
        raw = raw.replace(b'{"prompt":', b'{"prompt":"unverified","prompt":', 1)
    return raw


INVALID = ("missing_domain", "missing_seed", "wrong_seed", "bool_seed", "float_bits",
           "wrong_bits", "extra_row_field", "wrong_prompt", "nonfinite_metadata",
           "duplicate_domain", "duplicate_prompt", "nonfinite_exponent")


def exercise(domain, case, *, allowed=True):
    """Call the production entry points on a fresh isolated fixture."""
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        path = root / (domain + "-practice.json")
        raw = fixture(domain, case)
        path.write_bytes(raw)
        fake_trace = types.SimpleNamespace(trace=trace)
        with patch.object(evolution, "HERE", root), patch.object(evolution, "practice", generate), \
                patch.dict(sys.modules, {"trace_tool": fake_trace}):
            try:
                checked = evolution.check_packs()[domain]["status"]
            except Exception as exc:
                checked = "exception:" + type(exc).__name__
        repaired = remediation.repair_labels(path, domain, generate, trace,
                                            allowed=lambda: allowed)
        after = path.read_bytes()
        backup_dir = root / "remediation-backups"
        backups = list(backup_dir.glob("*.bak")) if backup_dir.exists() else []
        return dict(check=checked, repair=repaired["status"], unchanged=raw == after,
                    backup_count=len(backups), backup_exact=len(backups) == 1 and backups[0].read_bytes() == raw,
                    repaired_rows=json.loads(after)["rows"] == generate(domain, SEED)
                    if repaired["status"] == "repaired" else None)


class PracticeAdmissionTests(unittest.TestCase):
    def test_invalid_provenance(self):
        for domain in DOMAINS:
            for case in INVALID:
                with self.subTest(domain=domain, case=case):
                    out = exercise(domain, case)
                    self.assertEqual(out["check"], "review")
                    self.assertEqual(out["repair"], "blocked")
                    self.assertTrue(out["unchanged"])
                    self.assertEqual(out["backup_count"], 0)

    def test_legitimate_labels_and_rollback_copy(self):
        for domain in DOMAINS:
            for case in ("bad_label", "numeric_label"):
                with self.subTest(domain=domain, case=case):
                    out = exercise(domain, case)
                    self.assertEqual(out["check"], "review")
                    self.assertEqual(out["repair"], "repaired")
                    self.assertTrue(out["backup_exact"])
                    self.assertTrue(out["repaired_rows"])

    def test_healthy(self):
        for domain in DOMAINS:
            with self.subTest(domain=domain):
                out = exercise(domain, "healthy")
                self.assertEqual((out["check"], out["repair"]), ("checked", "healthy"))
                self.assertTrue(out["unchanged"])
                self.assertEqual(out["backup_count"], 0)

    def test_paused(self):
        for domain in DOMAINS:
            with self.subTest(domain=domain):
                out = exercise(domain, "bad_label", allowed=False)
                self.assertEqual((out["check"], out["repair"]), ("review", "deferred"))
                self.assertTrue(out["unchanged"])
                self.assertEqual(out["backup_count"], 0)

if __name__ == "__main__":
    unittest.main()
