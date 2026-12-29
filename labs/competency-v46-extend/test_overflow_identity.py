"""Synthetic differential qualification of the optional overflow identity."""
import unittest
from unittest.mock import patch

import experimental_overflow_identity as candidate
import test_extended_ccr as original
import test_extended_route_parity as parity
import extended_ccr as baseline
from bench_overflow_identity import BASELINE_SHA256
from pathlib import Path
import hashlib


class IndependentReference(original.CCRTests):
    """Reuse the existing independent C full-adder/subtractor reference."""
    def setUp(self):
        super().setUp()
        replacements = dict(extended_ccr=candidate.extended_ccr,
                            lookup_extended=candidate.lookup_extended,
                            experimental_route=candidate.experimental_route)
        context = patch.multiple(original, **replacements)
        context.start()
        self.addCleanup(context.stop)

    def test_extend_changes_signed_overflow_boundary(self):
        # X changes V both ways, so an ADD/SUB result without X is not a
        # valid intermediate. Test both initial Z states independently.
        for n in (8, 16, 32):
            sign = 1 << (n - 1)
            mask = (1 << n) - 1
            cases = (
                ("ADDX", 0, sign - 1, (0, 1)),
                ("ADDX", mask, sign, (1, 0)),
                ("SUBX", 0, sign, (0, 1)),
                ("SUBX", mask, sign - 1, (1, 0)),
            )
            for op, src, dst, expected in cases:
                for x in (0, 1):
                    for z in (0, 1):
                        self.compare(op, n, src, dst, x, z)
                        _, flags = candidate.extended_ccr(op, n, src, dst, x, z)
                        self.assertEqual(flags[3], expected[x])


class PinnedParity(parity.RouteParity):
    def setUp(self):
        src = Path(baseline.__file__)
        self.assertEqual(hashlib.sha256(src.read_bytes()).hexdigest(), BASELINE_SHA256)
        context = patch.multiple(parity, BASE=baseline, CAND=candidate)
        context.start()
        self.addCleanup(context.stop)


if __name__ == "__main__":
    unittest.main()
