import unittest
from legacy_field_split import diagnostic
from legacy_field_projection import expected


def row(x, hi=7, lo=4):
    return {"domain":"m68k", "family":"field",
            "prompt":f"M68K: Extract bits {hi}..{lo} inclusive of {x} (LSB=0).",
            "answer":str(expected(x, hi, lo))}


class SplitDiagnosticTests(unittest.TestCase):
    def test_outside_bits_not_independent(self):
        d = diagnostic([row(0x10)], [row(0x11), row(0x110), row(0x20)])
        self.assertEqual((d["baseline_shared_keys"],d["baseline_colliding_rows"]), (1,2))
        self.assertEqual(d["candidate_exclusive_distinct"],1)
        self.assertEqual(d["post_filter_shared_keys"],0)
        self.assertTrue(d["candidate_rows_accounted"])

    def test_dedup_exclusive_rows(self):
        d = diagnostic([row(0x10)], [row(0x20),row(0x21),row(0x120)])
        self.assertEqual((d["candidate_exclusive_rows"],d["candidate_exclusive_distinct"],
                          d["candidate_exclusive_redundant_rows"]),(3,1,2))

    def test_equal_answers_different_geometry(self):
        d = diagnostic([row(1,0,0)], [row(2,1,1),row(1,1,0),row(1,0,0)])
        self.assertEqual((d["baseline_shared_keys"],d["candidate_exclusive_distinct"]),(1,2))

    def test_width_bands(self):
        d=diagnostic([], [row(0,0,0),row(0,7,0),row(0,15,0),row(0,31,0)])
        self.assertEqual(d["candidate_exclusive_width_bands"],
                         {"1-4":1,"5-8":1,"9-16":1,"17-32":1})

    def test_other_rows_scope_explicit(self):
        d=diagnostic([{"domain":"arm64","family":"field"}],
                     [{"domain":"m68k","family":"other"},row(0)])
        self.assertEqual((d["reference_other_rows"],d["candidate_other_rows"]),(1,1))
        self.assertFalse(d["full_corpus_clearance"])
        self.assertFalse(d["evaluation_admitted"])
        self.assertFalse(d["training"])

    def test_invalid_prompt_rejected_on_either_side(self):
        bad=dict(row(0),prompt="bad")
        for a,b in (([bad],[row(1)]),([row(1)],[bad])):
            with self.assertRaisesRegex(ValueError,"unverified field"):
                diagnostic(a,b)

    def test_invalid_label_rejected_on_either_side(self):
        bad=dict(row(0),answer="1")
        for a,b in (([bad],[]),([],[bad])):
            with self.assertRaisesRegex(ValueError,"unverified field"):
                diagnostic(a,b)

    def test_non_mapping_rejected(self):
        with self.assertRaisesRegex(ValueError,"invalid row"):
            diagnostic([None],[])

    def test_all_shared_and_empty(self):
        for d in (diagnostic([row(0)],[row(0)]),diagnostic([],[])):
            self.assertEqual(d["candidate_exclusive_distinct"],0)
            self.assertEqual(d["post_filter_shared_keys"],0)
            self.assertTrue(d["candidate_rows_accounted"])

    def test_invariant_order_and_no_keys_emitted(self):
        a,b=[row(0),row(16)],[row(16),row(32),row(33)]
        d=diagnostic(a,b)
        self.assertEqual(d,diagnostic(reversed(a),reversed(b)))
        self.assertNotIn("prompt",str(d))
        self.assertNotIn("extract-field-u32",str(d))


if __name__=="__main__":
    unittest.main()
