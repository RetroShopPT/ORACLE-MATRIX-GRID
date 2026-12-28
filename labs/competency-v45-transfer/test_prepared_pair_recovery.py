"""Regression for a candidate-first paired run interrupted by its guard.

The transported fixture is original synthetic data. An arm by itself must
not become a published pair, nor be carried into a new attempt.
"""
from pathlib import Path
import tempfile
import unittest

from prepared_native_pair import prepare_offline, run_prepared_pair
from prepared_pair_transfer import build_bundle, materialize_bundle
from resumable_overlap import digest


class CandidateFirstRecoveryTests(unittest.TestCase):
    def test_candidate_finishes_baseline_guard_stops_fresh_pair_required(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            original = root / "original"
            manifest, manifest_sha = prepare_offline(original)
            bundle, bundle_sha = build_bundle(original, manifest, manifest_sha)
            first = root / "first"
            materialize_bundle(first, bundle, bundle_sha, manifest, manifest_sha)
            completed = []
            def record(label, result):
                completed.append((label, result))
            def guard():
                if completed:
                    raise RuntimeError("deadline")
            with self.assertRaisesRegex(RuntimeError, "deadline"):
                run_prepared_pair(first, manifest, manifest_sha, guard,
                                  order=(1, 0), record=record)
            self.assertEqual([label for label, _ in completed], ["candidate"])
            self.assertTrue((first / "candidate-authority/pin-0007.json").is_file())
            self.assertFalse((first / "baseline-journal/chunk-0007.json").exists())
            prior = {str(p.relative_to(first)): digest(p.read_bytes())
                     for p in first.rglob("*") if p.is_file()}
            with self.assertRaises(ValueError):
                run_prepared_pair(first, manifest, manifest_sha, lambda: None,
                                  order=(0, 1))
            self.assertEqual(prior, {str(p.relative_to(first)): digest(p.read_bytes())
                                    for p in first.rglob("*") if p.is_file()})
            # Neither arm is reused: a fresh directory has the same pinned
            # input, complete timings and the same independent verification.
            second = root / "second"
            materialize_bundle(second, bundle, bundle_sha, manifest, manifest_sha)
            pair = run_prepared_pair(second, manifest, manifest_sha, lambda: None,
                                     order=(0, 1))
            for key in ("pin", "tip", "summary"):
                self.assertEqual(pair["baseline"][key], pair["candidate"][key])
                self.assertEqual(pair["candidate"][key], completed[0][1][key])
            self.assertEqual(build_bundle(original, manifest, manifest_sha),
                             (bundle, bundle_sha))


if __name__ == "__main__":
    unittest.main()
