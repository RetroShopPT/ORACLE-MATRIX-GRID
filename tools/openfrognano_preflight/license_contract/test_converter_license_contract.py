"""Regression cases for evidence integrity; no candidate imports."""
import copy
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from converter_license_contract import inspect, read_evidence, run, sha

ROOT = Path(__file__).parent
RAW = (ROOT / "license-evidence.json").read_bytes()
E = read_evidence(RAW)
PINS = [r["pin"] for r in E["rows"]]
SOURCE = ROOT / "source-witness"

class Contract(unittest.TestCase):
    @unittest.skipUnless(SOURCE.is_dir(), "fetch pinned source witnesses; see report")
    def test_exact_review(self):
        r = run(ROOT)
        self.assertEqual(r["source_files_verified"], 12)
        self.assertEqual(r["source_declarations_matched"], 6)
        self.assertEqual(r["native_bundle_review_required"], 3)
        self.assertEqual(r["source_link_unconfirmed"], 1)
        self.assertEqual(r["artifact_clearance_count"], 0)
        self.assertFalse(r["wheel_download_authorized"])

    def test_manifest_tamper(self):
        with self.assertRaisesRegex(ValueError, "evidence_digest"):
            read_evidence(RAW.replace(b"blocked_license_review", b"eligible_for_artifact_verification", 1))

    def test_pin_fields(self):
        for key in ("version", "filename", "sha256", "metadata_sha256"):
            with self.subTest(key=key):
                pins = copy.deepcopy(PINS)
                pins[0][key] += "x"
                with self.assertRaisesRegex(ValueError, "pin_mismatch"):
                    inspect(E, SOURCE, pins)

    def test_duplicate_pin(self):
        with self.assertRaisesRegex(ValueError, "duplicate_pin"):
            inspect(E, SOURCE, PINS + PINS[:1])

    def test_missing_pin(self):
        with self.assertRaisesRegex(ValueError, "missing_pin"):
            inspect(E, SOURCE, PINS[1:])

    def test_wrong_report(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "wrong.json"
            p.write_text("{}")
            with self.assertRaisesRegex(ValueError, "alternative_report_digest"):
                run(ROOT, p)

    @unittest.skipUnless(SOURCE.is_dir(), "fetch pinned source witnesses; see report")
    def test_source_corrupt(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "src"
            shutil.copytree(SOURCE, p)
            f = p / "packaging-bsd.txt"
            f.write_bytes(f.read_bytes() + b"x")
            with self.assertRaisesRegex(ValueError, "source_digest"):
                inspect(E, p, PINS)

    @unittest.skipUnless(SOURCE.is_dir(), "fetch pinned source witnesses; see report")
    def test_dual_license_missing(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "src"
            shutil.copytree(SOURCE, p)
            (p / "packaging-apache.txt").unlink()
            with self.assertRaises(FileNotFoundError):
                inspect(E, p, PINS)

    @unittest.skipUnless(SOURCE.is_dir(), "fetch pinned source witnesses; see report")
    def test_no_license_shortcut(self):
        r = inspect(E, SOURCE, PINS)
        self.assertEqual(len(r["rows"]), 10)
        self.assertFalse(r["installed"])
        self.assertFalse(r["converter_executed"])

if __name__ == "__main__":
    unittest.main()
