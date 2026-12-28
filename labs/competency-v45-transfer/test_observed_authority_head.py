"""Supervisor restart contract: a valid local suffix is not an observed receipt.

Only original synthetic records, no models, corpus, or production paths.
The exact last observed (count, journal tip, authority marker) is supplied
by an independently verified outer receipt, under the pre-existing leases.
"""
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

import checkpoint_pins as cp
from resumable_overlap import digest, decode, encode
from overlap_journal import verify_journal
from test_multiple_anchor_suffixes import synthetic
from test_resume_directory import write_case


def exercise(case, *, strict, timings=None):
    snap, receipts, _ = synthetic()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        j, a = root / "journal", root / "authority"
        j.mkdir()
        a.mkdir()
        anchor = cp.AggregateAnchor(4, digest(receipts[3]), "c" * 64)
        kw = dict(run_sha256="b" * 64,
                  manifest_sha256=write_case(j, snap, receipts[:4])["manifest_sha256"],
                  anchor=anchor)
        observed = {4: (4, anchor.tip, anchor.receipt_sha256)}
        for count in (5, 6, 7):
            if case == "exact_anchor" or (case == "local_behind" and count == 7):
                break
            with (j / f"chunk-{count:04}.json").open("xb") as f:
                f.write(receipts[count-1])
            tip = digest(receipts[count-1])
            marker = cp.capture_pin(snap, j, a, verified_count=count,
                                    verified_tip=tip, **kw)
            observed[count] = (count, tip, marker)
        expected = observed[7] if 7 in observed else (
            7, digest(receipts[6]), "d" * 64)
        if case == "unobserved_suffix":
            expected = observed[6]
        elif case == "wrong_marker":
            expected = expected[:2] + ("e" * 64,)
        elif case == "wrong_tip":
            expected = (7, "e" * 64, expected[2])
        elif case in {"anchor_only", "exact_anchor"}:
            expected = observed[4]
        elif case == "orphan":
            (j / "chunk-0008.json").write_bytes(receipts[7])
        elif case == "tampered_pin":
            p = a / "pin-0006.json"
            record = decode(p.read_bytes())
            record["clearance"] = True
            p.write_bytes(encode(record))
        def inventory():
            return {str(p.relative_to(root)): p.read_bytes()
                    for p in root.rglob("*") if p.is_file()}
        before = inventory()
        start = time.perf_counter_ns()
        try:
            if strict:
                result = cp.recover_observed_pinned(
                    snap, j, a, observed_head=cp.ObservedHead(*expected), **kw)
            else:
                result = cp.recover_pinned(snap, j, a, **kw)
        except ValueError:
            elapsed = time.perf_counter_ns()-start
            accepted = False
        else:
            elapsed = time.perf_counter_ns()-start
            accepted = True
            actual_count = 4 if case == "exact_anchor" else 6 if case == "local_behind" else 7
            assert result.summary() == verify_journal(
                snap, receipts[:actual_count], digest(receipts[actual_count-1]))
            assert not result.summary()["clearance"]
            assert result.next_name == f"chunk-{actual_count+1:04}.json"
        assert inventory() == before
        if timings is not None:
            timings.append(elapsed/1e6)
        return accepted


EXPECTED = {
    "exact": True,
    "exact_anchor": True,
    "unobserved_suffix": False,
    "local_behind": False,
    "wrong_marker": False,
    "wrong_tip": False,
    "anchor_only": False,
    "orphan": False,
    "tampered_pin": False,
}


class ObservedAuthorityHeadTests(unittest.TestCase):
    def test_strict_external_head(self):
        for case, expected in EXPECTED.items():
            with self.subTest(case=case):
                self.assertEqual(exercise(case, strict=True), expected)

    def test_baseline_contract_difference(self):
        # The lower-level recovery contract remains backwards compatible:
        # it accepts locally valid pins irrespective of the outer receipt.
        accepted = {case: exercise(case, strict=False) for case in EXPECTED}
        self.assertEqual({k for k in EXPECTED if accepted[k] != EXPECTED[k]},
                         {"unobserved_suffix", "local_behind", "wrong_marker",
                          "wrong_tip", "anchor_only"})

    def test_observed_mismatch_precedes_replay(self):
        # The test fixture builds its pins using qualification; intercept
        # only the final strict recovery call, not the setup.
        original = cp.recover_observed_pinned
        def checked(*args, **kwargs):
            with patch.object(cp, "qualify_directory",
                              side_effect=AssertionError("journal replayed")):
                return original(*args, **kwargs)
        with patch.object(cp, "recover_observed_pinned", side_effect=checked):
            self.assertFalse(exercise("unobserved_suffix", strict=True))

    def test_malformed_external_heads(self):
        for args in ((True, "a"*64, "b"*64), (0, "a"*64, "b"*64),
                     (-1, None, None), (7, None, "b"*64),
                     (7, "a"*64, None), (7, "a"*64, "B"*64)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                cp.ObservedHead(*args)


if __name__ == "__main__":
    unittest.main()
