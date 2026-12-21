import json
import tempfile
import unittest
from pathlib import Path

from adapter_lineage import lineage_record, parent_record, verify_chain


class LineageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.runs = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def make(self, id, parent=None, legacy=False, domain="m68k"):
        run = self.runs / ("continuous-%06d" % id)
        adapter = run / "adapter"
        adapter.mkdir(parents=True)
        (adapter / "adapter_model.safetensors").write_bytes(("weights%d" % id).encode())
        (adapter / "adapter_config.json").write_text("{}")
        row = dict(domain=domain, revision="test-rev", curriculum_generation=44,
                   bank_sha256="synthetic", accepted_experimental=True,
                   prior_experimental=parent is not None)
        if not legacy:
            row["lineage"] = lineage_record(parent_record(parent) if parent else None, adapter)
        p = run / "report.json"
        p.write_text(json.dumps(row))
        return p

    def verify(self, p):
        return verify_chain(self.runs, p.parent.name)

    def test_fresh(self):
        self.assertEqual(self.verify(self.make(1))["status"], "verified")

    def test_inherited(self):
        self.assertEqual(self.verify(self.make(3, self.make(2, self.make(1))))["depth"], 3)
        self.assertEqual(self.verify(self.runs / "continuous-000003" / "report.json")["status"], "verified")

    def test_legacy_not_inferred(self):
        self.assertEqual(self.verify(self.make(2, self.make(1, legacy=True)))["status"], "legacy_unknown")

    def test_parent_report_changed(self):
        p = self.make(1)
        child = self.make(2, p)
        p.write_text(p.read_text() + " ")
        self.assertEqual(self.verify(child)["status"], "invalid")

    def test_parent_weights_changed(self):
        p = self.make(1)
        child = self.make(2, p)
        (p.parent / "adapter" / "adapter_model.safetensors").write_bytes(b"other")
        self.assertEqual(self.verify(child)["status"], "invalid")

    def test_parent_config_changed(self):
        p = self.make(1)
        child = self.make(2, p)
        (p.parent / "adapter" / "adapter_config.json").write_text('{"r":8}')
        self.assertEqual(self.verify(child)["status"], "invalid")

    def test_missing_parent(self):
        p = self.make(1)
        child = self.make(2, p)
        p.unlink()
        self.assertEqual(self.verify(child)["status"], "invalid")

    def test_cross_scope(self):
        p = self.make(1)
        self.assertEqual(self.verify(self.make(2, p, domain="arm64"))["status"], "invalid")

    def test_tampered_candidate(self):
        p = self.make(1)
        (p.parent / "adapter" / "adapter_model.safetensors").write_bytes(b"tamper")
        self.assertEqual(self.verify(p)["status"], "invalid")

    def test_inconsistent_flag(self):
        p = self.make(1)
        row = json.loads(p.read_text())
        row["prior_experimental"] = True
        p.write_text(json.dumps(row))
        self.assertEqual(self.verify(p)["status"], "invalid")

    def test_invalid_parent_path(self):
        p = self.make(2, self.make(1))
        row = json.loads(p.read_text())
        row["lineage"]["parent"]["run"] = "../outside"
        p.write_text(json.dumps(row))
        self.assertEqual(self.verify(p)["status"], "invalid")

    def test_chain_limit(self):
        p = self.make(2, self.make(1))
        self.assertEqual(verify_chain(self.runs, p.parent.name, limit=1)["status"], "invalid")


if __name__ == "__main__":
    unittest.main()
