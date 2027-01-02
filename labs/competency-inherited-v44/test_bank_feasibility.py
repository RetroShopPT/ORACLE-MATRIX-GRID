import unittest
from bank_feasibility import assess_bank_quota, byte_universes, BYTE_FAMILIES

# Independent synthetic projection fixture with the same finite-domain
# cardinalities but no project data or actual frozen evaluation operands.
def question(f, x, y):
    value = ((x >> BYTE_FAMILIES[f]) & 255) if f in BYTE_FAMILIES else ((x + y) & 255)
    return {"prompt": f"{f}:{x}:{y}", "answer": str(value)}

def key(row):
    try:
        f, x, y = map(int, row["prompt"].split(":"))
    except (ValueError, KeyError):
        return None
    if f in BYTE_FAMILIES:
        return (f, (x >> BYTE_FAMILIES[f]) & 255)
    return (f, x, y)

def baseline():
    cases = [(f, j * 0x01010101, 42) for f in range(10) for j in (1, 2)]
    return [question(*c) for c in cases], cases

class BankTests(unittest.TestCase):
    def run_audit(self, bank, rows=None, cases=None, **kw):
        base, coords = baseline()
        return assess_bank_quota(question, key, base if rows is None else rows,
            coords if cases is None else cases, bank, **kw)

    def test_exact_disjoint_but_projected_saturated(self):
        bank = [question(f, v << shift, 0) for f, shift in BYTE_FAMILIES.items()
                for v in range(256)]
        r = self.run_audit(bank)
        self.assertEqual(r["baseline_exact_hits"], 0)
        self.assertEqual(r["baseline_projected_hits"], 8)
        self.assertEqual(r["impossible_families"], [3,4,7,8])
        self.assertEqual(r["strict_status"], "quota_proven_impossible")
        self.assertFalse(r["evaluation_admitted"])
        self.assertEqual(r["families"]["3"]["remaining_upper_bound"], 0)

    def test_one_remaining_less_than_quota(self):
        r = self.run_audit([question(3, v, 0) for v in range(255)])
        self.assertEqual(r["impossible_families"], [3])
        self.assertEqual(r["families"]["3"]["remaining_upper_bound"], 1)

    def test_two_remaining_not_proof_of_feasibility(self):
        r = self.run_audit([question(3, v, 0) for v in range(254)])
        self.assertEqual(r["impossible_families"], [])
        self.assertEqual(r["families"]["3"]["remaining_upper_bound"], 2)
        self.assertEqual(r["strict_status"], "requires_separate_disjoint_selection")

    def test_no_hits_not_admission(self):
        r = self.run_audit([question(0, 123, 456)])
        self.assertEqual(r["strict_status"], "baseline_no_bank_hits_only")
        self.assertFalse(r["evaluation_admitted"])

    def test_exact_hit_also_projected(self):
        rows, _ = baseline()
        r = self.run_audit([rows[0]])
        self.assertEqual((r["baseline_exact_hits"], r["baseline_projected_hits"]), (1,1))

    def test_duplicates_do_not_inflate_coverage(self):
        r = self.run_audit([question(3, 0, 0)] * 1000)
        self.assertEqual(r["bank_presentations"], 1000)
        self.assertEqual(r["families"]["3"]["covered_finite_keys"], 1)

    def test_unrecognized_bank_fails(self):
        with self.assertRaisesRegex(ValueError, "projection"):
            self.run_audit([{"prompt":"unknown"}])

    def test_finite_grammar_changed_fails(self):
        def changed(row):
            return tuple(map(int, row["prompt"].split(":")))
        with self.assertRaisesRegex(ValueError, "invariant"):
            byte_universes(question, changed)

    def test_baseline_mismatch_fails(self):
        rows, _ = baseline()
        rows[0]["answer"] = "99999"
        with self.assertRaisesRegex(ValueError, "mismatch"):
            self.run_audit([question(0,0,0)], rows=rows)

    def test_duplicate_baseline_fails(self):
        rows, cases = baseline()
        rows[1], cases[1] = rows[0], cases[0]
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.run_audit([question(0,0,0)], rows=rows,cases=cases)

    def test_invalid_quota_and_empty_bank(self):
        with self.assertRaisesRegex(ValueError, "quota"):
            self.run_audit([question(0,0,0)], quota=True)
        with self.assertRaisesRegex(ValueError, "empty bank"):
            self.run_audit([])

if __name__ == "__main__":
    unittest.main()
