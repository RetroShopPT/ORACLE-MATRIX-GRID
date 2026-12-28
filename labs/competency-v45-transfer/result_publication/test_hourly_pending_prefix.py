import hashlib
import unittest
from datetime import datetime, timedelta
from hourly_pending_prefix import PendingEvidenceError, remaining_pending_hours


def case(n, planned, read, claimed):
    start = datetime(2030, 12, 31, 20)
    hours = [(start + timedelta(hours=i)).strftime("%Y-%m-%dT%H") for i in range(n)]
    evidence = {h: hashlib.sha256(("synthetic:" + h).encode()).hexdigest() for h in hours}
    def prefix(k):
        return {h: evidence[h] for h in hours[:k]}
    return hours, prefix(planned), prefix(read), prefix(claimed)


class CursorTests(unittest.TestCase):
    def test_all_prefixes(self):
        for n in range(1, 17):
            for p in range(n+1):
                for v in range(p+1):
                    for c in range(v+1):
                        args = case(n, p, v, c)
                        expected = [h for h in args[0] if h not in args[2]]
                        self.assertEqual(remaining_pending_hours(*args), expected)

    def test_no_plan_no_publication(self):
        a = case(5, 0, 0, 0)
        self.assertEqual(remaining_pending_hours(*a), a[0])
    
    def test_plan_not_publication(self):
        a = case(5, 1, 0, 0)
        self.assertEqual(remaining_pending_hours(*a), a[0])

    def test_crash_after_readback_before_receipt(self):
        a = case(5, 5, 3, 0)
        self.assertEqual(remaining_pending_hours(*a), a[0][3:])

    def test_complete(self):
        self.assertEqual(remaining_pending_hours(*case(5, 5, 5, 5)), [])

    def test_receipt_without_readback_fails(self):
        with self.assertRaises(PendingEvidenceError):
            remaining_pending_hours(*case(5, 5, 0, 1))
    
    def test_readback_without_plan_fails(self):
        with self.assertRaises(PendingEvidenceError):
            remaining_pending_hours(*case(5, 0, 1, 0))

    def test_readback_conflict_fails(self):
        h,p,v,c = case(5, 5, 2, 1)
        v[h[1]] = "0"*64
        with self.assertRaises(PendingEvidenceError):
            remaining_pending_hours(h,p,v,c)

    def test_receipt_conflict_fails(self):
        h,p,v,c = case(5, 5, 2, 1)
        c[h[0]] = "0"*64
        with self.assertRaises(PendingEvidenceError):
            remaining_pending_hours(h,p,v,c)

    def test_sparse_evidence_fails(self):
        for which in range(1,4):
            args = list(case(5, 4, 3, 2))
            del args[which][args[0][0]]
            with self.assertRaises(PendingEvidenceError):
                remaining_pending_hours(*args)

    def test_foreign_evidence_fails(self):
        for which in range(1,4):
            args = list(case(5, 4, 3, 2))
            args[which]["2032-01-01T00"] = "0"*64
            with self.assertRaises(PendingEvidenceError):
                remaining_pending_hours(*args)

    def test_invalid_hash_fails(self):
        for bad in (None, 42, "f"*63, "G"*64, "F"*64):
            args = list(case(5, 4, 3, 2))
            args[3][args[0][0]] = bad
            with self.assertRaises(PendingEvidenceError):
                remaining_pending_hours(*args)

    def test_bad_windows_fail(self):
        for hours in ([], ["2030-01-01T01","2030-01-01T03"], ["2030-02-30T00"],
                      ["2030-01-01T24"], ["2030-01-01T01","2030-01-01T01"],
                      ["2030-01-01T01+00:00"], "2030-01-01T01"):
            with self.assertRaises(PendingEvidenceError):
                remaining_pending_hours(hours, {}, {}, {})

    def test_mapping_order_not_semantic(self):
        h,p,v,c = case(5, 5, 3, 2)
        self.assertEqual(remaining_pending_hours(h, dict(reversed(list(p.items()))),
             dict(reversed(list(v.items()))), dict(reversed(list(c.items())))), h[3:])


if __name__ == "__main__":
    unittest.main()
