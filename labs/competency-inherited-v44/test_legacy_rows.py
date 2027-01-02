"""Original diagnostic fixtures, excluded from training."""
import unittest

import bench_legacy_rows as b
from carry_sources import audit_sources
from legacy_rows import MAX_BYTES, checked_legacy_snapshot as check


class LegacyRows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.keys = b.fixture()
        cls.raw = b.encode(cls.rows)

    def verify(self, raw, keys=None):
        return check(raw, *b.manifest(self.keys if keys is None else keys), b.digest(raw))

    def test_paired_faults(self):
        self.assertEqual(len(set(self.keys)), 96)
        self.assertEqual(b.digest(self.raw),
                         "d0b891a7813afb03eccbfb0aed5ebd0fc4e0f00047911e196214fe30e0932aa1")
        for fn, rejected in ((b.baseline, 0), (check, 96)):
            self.assertEqual(b.score(fn, self.rows, self.keys),
                             dict(correct_rows=96, single_faults=96, rejected=rejected))

    def test_first_failure_no_row_echo(self):
        rows = self.rows.copy()
        for i in (0, 31, 32, 63, 64, 95):
            rows[i] = dict(rows[i], answer="invalid")
            with self.assertRaisesRegex(ValueError, f"^invalid legacy row or answer at line {i+1}$"):
                self.verify(b.encode(rows))
            rows[i] = self.rows[i]
        rows[70] = rows[40] = rows[0]
        with self.assertRaisesRegex(ValueError, "^legacy projection mismatch at line 41$"):
            self.verify(b.encode(rows))

    def test_bind_source_and_all_projection_streams(self):
        streams, pins = b.manifest(self.keys)
        with self.assertRaises(ValueError):
            check(self.raw[:-1], streams, pins, b.digest(self.raw))
        streams["earlier"] = self.keys[:1]
        with self.assertRaises(ValueError):
            check(self.raw, streams, pins, b.digest(self.raw))
        self.assertEqual(self.verify(self.raw[:-1]), self.verify(self.raw))

    def test_reordered_replayed_and_missing(self):
        for rows in (self.rows[::-1], self.rows[:-1]+self.rows[:1],
                     self.rows[1:], self.rows+self.rows[:1]):
            with self.assertRaises(ValueError):
                self.verify(b.encode(rows))

    def test_wrong_schema_and_grammar(self):
        row = self.rows[0]
        for patch in (dict(domain="arm64"), dict(family="other"), dict(answer=0),
                      dict(answer=False), dict(family=[]), dict(answer="00"),
                      dict(extra=""), dict(prompt=row["prompt"].replace("16", "8")),
                      dict(prompt=row["prompt"].replace("131069", "4294967296"))):
            with self.subTest(patch=list(patch)), self.assertRaises(ValueError):
                self.verify(b.encode([dict(row, **patch)]), self.keys[:1])

    def test_strict_json(self):
        line = self.raw.splitlines()[0]
        for raw in (b"", b"\n", b"[]", b"\xff", b"{" + b'"domain":"m68k",' + line[1:],
                    b" " * 1025 + line, line + b"\r\n", line+b"\n\n",
                    b" " * (1 + MAX_BYTES), bytearray(line)):
            with self.assertRaises(ValueError):
                self.verify(raw, self.keys[:1])

    def test_no_add_byte_equivalence_or_admission(self):
        snapshot = self.verify(self.raw)
        report = audit_sources([], snapshot)
        self.assertEqual(report["by_source"]["legacy"]["carry_rows"], 0)
        for k in ("provenance_verified", "evaluation_admitted", "training", "promoted"):
            self.assertFalse(report[k])
        keys = self.keys.copy()
        keys[0] = ("m68k", "add.b-c", 1, 253)
        with self.assertRaisesRegex(ValueError, "projection mismatch at line 1$"):
            self.verify(self.raw, keys)

    def test_same_result_different_field(self):
        # Both extractions yield 1. Position must still match.
        row = dict(domain="m68k", family="field", answer="1",
                   prompt="M68K: Extract bits 1..1 inclusive of 3 (LSB=0).")
        with self.assertRaisesRegex(ValueError, "projection mismatch"):
            self.verify(b.encode([row]), [("m68k", "extract-field-u32", 0, 0, 1)])
