import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import olie_div as div


class TestDivision(unittest.TestCase):
    def test_reference(self):
        for text in ("No 68000, como ficam as flags do CCR em caso de overflow na DIVU.W?",
                     "MC68000 CCR com overflow na DIVS", "No M68K, quais são as flags do CCR com overflow na DIVS.W?"):
            row = div.lookup_div(text)
            for part in ("X mantém", "N e Z ficam indefinidos", "V=1 e C=0", "inalterado"):
                self.assertIn(part, row["answer"])
            self.assertFalse(row["generation_performed"])

    def test_results(self):
        for op, dst, src, want in (
            ("divs", 0xfffffff9, 3, (0xfffffffe, -2, -1, 8)),
            ("divs", 7, 0xfffd, (0x0001fffe, -2, 1, 8)),
            ("divs", 0xffff8000, 1, (0x8000, -32768, 0, 8)),
            ("divu", 65535, 1, (65535, 65535, 0, 8)),
            ("divu", 1, 2, (65536, 0, 1, 4)),
            ("divs", 0x80000000, 0xffff, (0x80000000, None, None, 2)),
            ("divu", 65536, 1, (65536, None, None, 2))):
            self.assertEqual(div.result(op, dst, src), want)
            answer = div.lookup_div(f"68000 {op}.W src={src} dst=0x{dst:X}")["answer"]
            self.assertIn(f"DST=0x{want[0]:08X}", answer)

    def test_no_interception(self):
        for text in ("68000 DIVS.W src=65536 dst=42",
                     "68000 DIVU.W src=1 dst=4294967296", "68000 DIVU.W src=-1 dst=1",
                     "68000 DIVU.L src=1 dst=1", "68020 DIVS.W src=3 dst=7",
                     "M68K ADD.B src=1 dst=127", "68000 CCR com overflow na DIVU e divisão por zero",
                     "68000 CCR com overflow na DIVU.L", "olá", "1 + 1", "a" * 1000):
            self.assertIsNone(div.lookup_div(text))

    def test_zero(self):
        for op in ("DIVU", "DIVS"):
            for src in ("0", "0x0000"):
                for dst in ("0", "42", "0x80000000", "0xffffffff"):
                    row = div.lookup_div(f"68000 {op}.W src={src} dst={dst}")
                    self.assertIn("exceção 5", row["answer"])
                    self.assertFalse(row["generation_performed"])
        self.assertIsNone(div.lookup_div("68000 DIVU.W src=0 dst=4294967296"))
        with self.assertRaises(ZeroDivisionError):
            div.result("divu", 1, 0)

    def test_disable(self):
        with tempfile.TemporaryDirectory() as d, patch.object(div, "OFF", Path(d)):
            self.assertIsNone(div.lookup_div("68000 DIVU.W src=1 dst=2"))
            self.assertIsNone(div.lookup_div("68000 DIVU.W src=0 dst=2"))


if __name__ == "__main__":
    unittest.main()
