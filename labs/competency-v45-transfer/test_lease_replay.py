import unittest
from lease_replay import intervals, overlaps, score, replay


class ReplayTests(unittest.TestCase):
    def test_merge_and_boundaries(self):
        self.assertEqual(intervals([(10, 5), (11, 4), (30, 2)], 0),
                         [(5, 11), (28, 30)])
        spans = intervals([(10, 5)], 2)
        for t in (3, 5, 10, 12):
            self.assertTrue(overlaps(spans, t))
        self.assertFalse(overlaps(spans, 12.01))

    def test_bad_trace(self):
        for v in [(1, 0), (1, -1), (1, float("nan")), (1, 901), (True, 1)]:
            with self.assertRaises(ValueError):
                intervals([v], 0)

    def test_counts_are_not_success_claims(self):
        result = score([(1, 310, True), (2, 610, False)], [(305, 315)], 0)
        self.assertEqual(result["overlaps"], 1)
        self.assertEqual(result["no_observed_overlap"], 1)
        self.assertEqual(result["actual_baseline_denials"], 1)
        self.assertEqual(result["baseline_denial_rows_overlapped"], 1)

    def test_outside_slot_not_dropped(self):
        s = score([(1, 595, True)], [], 10)
        self.assertEqual(s["outside_slot"], 1)
        self.assertEqual(s["rows"], 1)
        self.assertEqual(s["no_observed_overlap"], 0)

    def test_invalid_cycles(self):
        for bad in ([(1, 600, False)], [(1, 310, True), (1, 320, False)],
                    [(1, 310, 1)]):
            with self.assertRaises(ValueError):
                score(bad, [], 0)

    def test_calibration_only_and_tie(self):
        # Offset 20 is first to clear calibration, but collides on later rows.
        cal = [(1, 310, True)]
        heldout = [(2, 610, False)]
        reports = [(325, 20), (635, 10)]
        x = replay(cal, heldout, reports, 2)
        self.assertEqual(x["selected_offset_seconds"], 20)
        self.assertEqual(x["sensitivity"]["2"]["heldout_baseline"]["overlaps"], 0)
        self.assertEqual(x["sensitivity"]["2"]["heldout_candidate"]["overlaps"], 1)
        self.assertEqual(replay(cal, heldout, [], 2)["selected_offset_seconds"], 0)

    def test_report_after_cutoff_cannot_change_selection(self):
        cal=[(1, 550, True)]; heldout=[(2, 610, True)]
        # An interval ending after cutoff overlaps calibration, but is unavailable there.
        self.assertEqual(replay(cal, heldout, [(620, 100)], 2)["selected_offset_seconds"],0)

    def test_periods_disjoint(self):
        with self.assertRaises(ValueError):
            replay([(1, 310, True)], [(1, 320, True)], [], 2)


if __name__ == "__main__":
    unittest.main()
