import unittest
from model_output_gate import canonical_candidate, diagnose, report
from target_curriculum import curriculum

class ModelOutputGateTests(unittest.TestCase):
    def test_strict_and_markdown(self):
        controls = [
            ("ARM64", "eor w0, w0, w1", "```asm\neor w0, w0, w1\n```"),
            ("NEON", "veorq_u8(x, y)", "```cpp\nveorq_u8(x, y)\n```"),
            ("Metal", "x ^ y", "```metal\nx ^ y\n```"),
            ("VHDL", "x xor y", "```vhdl\nx xor y\n```"),
        ]
        for lang, plain, marked in controls:
            self.assertEqual(canonical_candidate(lang,plain)[1],"strict")
            self.assertEqual(canonical_candidate(lang,marked)[1],"format_recovered")
            self.assertEqual(canonical_candidate(lang,'`'+plain+'`')[1],"format_recovered")

    def test_fail_closed(self):
        for lang in ("ARM64", "NEON", "Metal", "VHDL"):
            for attempt in ("The answer is x xor y", "```python\nx ^ y\n```", "x ^ y\nrm -rf /", "```asm\nx ^ y\n```\nmore", "", "x"*3000):
                self.assertIsNone(canonical_candidate(lang,attempt)[0])

    def test_semantics_remain_separate(self):
        _,hold=curriculum(20804)
        for row in hold:
            d=diagnose(row['family'],row['answer'],row['spec'])
            self.assertTrue(d['grammar_valid'])
            self.assertTrue(d['semantic_valid'])
            self.assertFalse(d['independent_native_validation'])
        wrong=diagnose('VHDL','x and y',['xor','x',0])
        self.assertTrue(wrong['grammar_valid']);self.assertFalse(wrong['semantic_valid'])
        self.assertIsNone(wrong['canonical_sha256']) if not wrong['grammar_valid'] else None

    def test_aggregate_without_raw(self):
        _,hold=curriculum(20804)
        results=report([x['answer'] for x in hold],hold)
        self.assertEqual(results['semantic_count'],12)
        self.assertEqual(results['grammar_count'],12)
        self.assertFalse('outputs' in results)
