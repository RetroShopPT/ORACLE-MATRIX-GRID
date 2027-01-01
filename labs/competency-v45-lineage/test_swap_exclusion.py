import unittest
from swap_exclusion import audit_swap, orbit, swap


def example(x, y=0, menu=False):
    prompt = f"NEO68000 SWAP D0 (D0=w0, D1=w1). Ignore flags. w0={x}, w1={y}. "
    if menu:
        return dict(domain="arm64", family="translate", answer="3", prompt=prompt+
                    "Which equivalent ARM64 instruction for all inputs? 1) add w0,w0,w1 "
                    "2) mvn w0,w0 3) ror w0,w0,#16 4) sxth w0,w0 Return option number.")
    return dict(domain="arm64", family="execute", answer=str(x % 65536 * 65536 + x // 65536),
                prompt=prompt+"After ror w0,w0,#16 unsigned w0?")


class TestSwap(unittest.TestCase):
    def test_reverse_and_duplicate(self):
        r = audit_swap([1, 2], [1, 2], {"a":[example(1, 3), example(65536, 7)],
                                        "b":[example(65536, 2, True)]})
        self.assertEqual(r["flagged_pairs"], 1)
        self.assertEqual(r["sources"]["a"]["execute_reverse"], 1)
        self.assertEqual(r["sources"]["a"]["execute_direct"], 1)
        self.assertEqual(r["sources"]["b"]["translate_reverse"], 1)

    def test_irrelevant_d1(self):
        self.assertEqual(audit_swap([1],[1],{"train":[example(2, 1)]})["flagged_pairs"], 0)

    def test_invalid_operands(self):
        for x in (True, False, 1., -1, 2**32, None, "1"):
            for direct, split in (([x],[1]), ([1],[x])):
                with self.assertRaises(ValueError):
                    audit_swap(direct, split, {"a":[example(2)]})

    def test_reject_degenerate(self):
        for xs in ([], [1,1], [1,65536], [0], [65537], [0xffffffff]):
            with self.assertRaises(ValueError):
                audit_swap(xs, xs, {"a":[example(2)]})

    def test_reject_different_order_or_direction(self):
        for xs in ([2,1], [65536,2], [1], [1,2,3]):
            with self.assertRaises(ValueError):
                audit_swap([1,2], xs, {"a":[example(3)]})

    def test_fail_closed(self):
        for s in ({}, {"a":[]}, {"a":[dict(example(2),answer="3")]}):
            with self.assertRaises(ValueError):
                audit_swap([1],[1],s)

    def test_pairs(self):
        for x in range(1, 65536):
            self.assertEqual(orbit(x), orbit(x * 65536))
            self.assertEqual(swap(swap(x)), x)
            self.assertEqual(swap(x * 65537), x * 65537)
