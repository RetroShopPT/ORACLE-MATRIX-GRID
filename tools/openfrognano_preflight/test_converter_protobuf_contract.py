"""Synthetic gate regressions. No wheel, model, or third-party code execution."""
import ast
import tempfile
import unittest

from converter_protobuf_contract import (
    classify, matrix, generated_requirement, parse_pinned, GEN_REQUIRED, PINS,
)

GOOD = dict(package_present=True, decode_error=True, validator_present=True,
            domain="PUBLIC", bypass=False)

def status(version=(7,37,1), **overrides):
    return classify(version, **dict(GOOD, **overrides))

def generated(version="7, 36, 1", domain="PUBLIC", suffix="''", duplicate=False):
    code = ("from google.protobuf import runtime_version as _runtime_version\n"
            f"_runtime_version.ValidateProtobufRuntimeVersion(_runtime_version.Domain.{domain},"
            f" {version}, {suffix}, 'sentencepiece_model.proto')\n")
    return ast.parse(code + (code if duplicate else ""))


class GateTests(unittest.TestCase):
    def test_exact_pins(self):
        self.assertEqual(status(), "static_version_check_passes")
        self.assertEqual(status((4,25,9), validator_present=False), "missing_validator")

    def test_full_tuple(self):
        for v in [(4,25,9),(7,35,999),(7,36,0)]:
            self.assertEqual(status(v), "older_runtime")
        for v in [(7,36,1),(7,36,2),(7,37,1),(8,0,0)]:
            self.assertEqual(status(v), "static_version_check_passes")

    def test_no_bypass(self):
        self.assertEqual(status(bypass=True), "bypass_forbidden")

    def test_domain(self):
        self.assertEqual(status(domain="GOOGLE_INTERNAL"), "domain_mismatch")

    def test_import_requirements(self):
        self.assertEqual(status(package_present=False), "missing_dependency")
        self.assertEqual(status(decode_error=False), "missing_dependency")
        self.assertEqual(status(validator_present=False), "missing_validator")

    def test_invalid(self):
        for v in [(7,True,1), [7,37,1], (7,37), (-1,37,1), ("7",37,1)]:
            self.assertEqual(status(v), "invalid_metadata")
        self.assertEqual(status(validator_present=1), "invalid_metadata")
        self.assertEqual(status(domain="unknown"), "invalid_metadata")

    def test_generated_declaration(self):
        self.assertEqual(generated_requirement(generated()), GEN_REQUIRED)

    def test_unversioned_not_approved(self):
        self.assertIsNone(generated_requirement(ast.parse("x = 1")))

    def test_ambiguous_generated(self):
        for g in [generated(duplicate=True), generated(domain="GOOGLE_INTERNAL"),
                  generated(suffix="'-rc1'"), generated(version="7, True, 1")]:
            with self.assertRaises(ValueError):
                generated_requirement(g)

    def test_pins_reject_mutation(self):
        from pathlib import Path
        with tempfile.TemporaryDirectory() as root:
            name = next(iter(PINS))
            (Path(root)/(name+".py")).write_text("print('not executed')")
            with self.assertRaisesRegex(ValueError, "source_identity"):
                parse_pinned(root)

    def test_matrix(self):
        x = matrix()
        self.assertEqual((x["cases"],x["expected_static_pass"],x["baseline_correct"],
                          x["candidate_correct"],x["baseline_false_accept"],x["candidate_false_accept"]),
                         (224,4,172,224,52,0))
        self.assertFalse(x["runtime_executed"])

if __name__ == "__main__":
    unittest.main()
