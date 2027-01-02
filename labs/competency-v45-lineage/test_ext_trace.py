import unittest

from bench_ext import OP, direct, fixtures
from ext_trace import diagnose
from test_v45_semantic_audit import row
from v45_semantic_audit import OPS, keys


class ExtTrace(unittest.TestCase):
    def test_exhaustive_destination_and_first_fault(self):
        for word in range(65536):
            raw = word.to_bytes(2, "big")
            signed = int.from_bytes(raw, "big", signed=True)
            result = signed % (1 << 32)
            item = row(OP, 0xDEAD0000 | word, 42, answer=result)
            sign = int(signed < 0)
            trace = (word, sign, 65535 if sign else 0, result)
            self.assertEqual(diagnose(item, trace), (True, "ok"))
            self.assertEqual(diagnose(item, [word ^ 1, sign ^ 1, 0, 0]),
                             (result == 0, "word"))

    def test_same_destination_different_first_fault(self):
        item = row(OP, 0x00008000, answer=0xFFFF8000)
        for trace, stage in [
            ((32768, 0, 0, 32768), "sign"),
            ((32768, 1, 0, 32768), "fill"),
            ((32768, 1, 65535, 32768), "write"),
        ]:
            self.assertEqual(direct(item, trace), (False, "unknown"))
            self.assertEqual(diagnose(item, trace), (False, stage))

    def test_disjoint_cascades(self):
        values = [int.from_bytes(w.to_bytes(2, "big"), "big", signed=True) % 2**32
                  for w in range(65536)]
        seen = {keys(item)[2] for item, _, _ in fixtures(values)}
        self.assertEqual(len(seen), 256)
        for i in range(512):
            word = (i * 127 + 13) % 65536
            while (OP, (word,)) in seen:
                word = (word + 1) % 65536
            result = values[word]
            item = row(OP, word + (i << 16), i**2, answer=result, cpu=68020)
            seen.add(keys(item)[2])
            steps = [word, result >> 31, result >> 16, result]
            for j in range(i % 4, 4):
                steps[j] ^= 1
            first = ("word", "sign", "fill", "write")[i % 4]
            self.assertEqual(diagnose(item, steps), (False, first))
        self.assertEqual(len(seen), 768)

    def test_masked_error(self):
        item = row(OP, 0xFACE7FFF, answer=32767)
        self.assertEqual(diagnose(item, (32767, 1, 0, 32767)), (True, "sign"))

    def test_no_trace_no_attribution(self):
        item = row(OP, 0xAAAAFFFF, answer=0xFFFFFFFF)
        for value in (0xFFFFFFFF, 0xFFFF):
            self.assertEqual(diagnose(item, value), (value == 0xFFFFFFFF, "unknown"))

    def test_reject_malformed(self):
        item = row(OP, answer=0)
        for bad in (None, True, 0.0, "0", -1, 2**32, {}, (), [0]*3, [0]*5):
            with self.assertRaises(ValueError):
                diagnose(item, bad)
        for i, limit in enumerate((65536, 2, 65536, 2**32)):
            for bad in (True, -1, limit, "1", None, 1.0):
                trace = [1, 0, 0, 0]
                trace[i] = bad
                with self.assertRaises(ValueError):
                    diagnose(item, trace)

    def test_reject_foreign_or_invalid_rows(self):
        for bad in (None, {}, row(OP, answer=1), row("SWAP D0", answer=0),
                    row(OP, options=list(OPS.values())[-4:]),
                    row(OP, 2**32, answer=0), dict(row(OP, answer=0), domain="m68k")):
            with self.assertRaises(ValueError):
                diagnose(bad, (0, 0, 0, 0))

    def test_effective_overlap_across_cpu_and_unused_bits(self):
        first = row(OP, 0x81110008, 12, answer=8)
        alias = row(OP, 0xDEAD0008, 99, answer=8, cpu=68060)
        novel = row(OP, 0x00008008, 12, answer=0xFFFF8008)
        self.assertEqual(keys(first)[2], keys(alias)[2])
        self.assertNotEqual(keys(first)[2], keys(novel)[2])


if __name__ == "__main__":
    unittest.main()
