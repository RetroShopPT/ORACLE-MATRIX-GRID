import random
import unittest

from ext_exposure import exposure, OP
from test_v45_semantic_audit import row
from v45_semantic_audit import OPS, overlap


def sample(x, menu=False, y=0, cpu=68000):
    word = x % 65536
    answer = word if word < 32768 else 2**32 + word - 65536
    if menu:
        return row(OP, x, y, options=list(OPS.values())[-4:], cpu=cpu)
    return row(OP, x, y, answer=answer, cpu=cpu)


def material(x, arm):
    domain, reg, op = (("arm64", "W", "sxth w0,w0") if arm
                       else ("m68k", "D", "EXT.L D0"))
    return domain, dict(prompt=f"{reg}0={x}, {reg}1=5. {op}. Unsigned {reg}0?",
                        operand_bits=32, answer=sample(x)["answer"])


class TestExposure(unittest.TestCase):
    def test_numeric_precedes_menu_and_union_is_unique(self):
        src = [sample(5), sample(5, True), sample(6, True)]
        dst = [sample(65541), sample(6), sample(6, y=9), sample(7), sample(8)]
        out = exposure(src, dst, practice=[material(6, False), material(7, True)])
        self.assertEqual(out["train_numeric_hits"], {"rows": 1, "distinct": 1})
        self.assertEqual(out["train_menu_only_hits"], {"rows": 2, "distinct": 1})
        self.assertEqual(out["practice_hits"], {"rows": 3, "distinct": 2})
        self.assertEqual(out["any_exposure"], {"rows": 4, "distinct": 3})
        self.assertFalse(out["clearance"])

    def test_menu_only_is_not_a_numeric_test(self):
        out = exposure([sample(0)], [sample(0, True), sample(2, True)])
        self.assertEqual(out["target_menus"], 2)
        self.assertFalse(out["numeric_comparable"])
        self.assertEqual(out["any_exposure"]["rows"], 0)

    def test_menu_only_source_is_not_numeric_training(self):
        out = exposure([sample(0xBEEF8000, True)], [sample(32768)])
        self.assertFalse(out["numeric_comparable"])
        self.assertEqual(out["train_menu_only_hits"]["rows"], 1)
        self.assertEqual(out["train_numeric_hits"]["rows"], 0)

    def test_ignored_bits_and_cpu(self):
        dst = [sample(0xABCDFFFF, y=456, cpu=68060), sample(0x7FFF)]
        out = exposure([sample(65535)], dst, practice=[
            material(65535, False), material(0xDEADFFFF, True)])
        self.assertEqual(out["practice_distinct"], 1)
        self.assertEqual(out["any_exposure"]["rows"], 1)
        self.assertTrue(out["numeric_comparable"])

    def test_both_practice_grammars(self):
        for arm in (True, False):
            for value in (0, 32767, 32768, 65535, 2**32-1):
                out = exposure([sample(1)], [sample(value)], practice=[material(value, arm)])
                self.assertEqual(out["practice_hits"]["rows"], 1)

    def test_reject_invalid_practice(self):
        domain, item = material(32768, True)
        for bad in ((domain, dict(item, answer="32768")), ("m68k", item),
                    (domain, dict(item, operand_bits=8)), (domain, dict(item, extra=5)),
                    (domain, dict(item, operand_bits=True)), [], "xx", (domain, None)):
            with self.assertRaises(ValueError):
                exposure([sample(0)], [sample(1)], practice=[bad])

    def test_invalid_or_incomplete_scopes(self):
        a = sample(0)
        for bad in ([], [a]*100000, [None], [dict(a, answer="1")],
                    [row("SWAP D0", answer=0)], [dict(a, prompt="x"*513)]):
            with self.assertRaises(ValueError):
                exposure(bad, [a])
            with self.assertRaises(ValueError):
                exposure([a], bad)

    def test_paired_reference(self):
        rng = random.Random(675)
        for _ in range(40):
            src, dst = [], []
            numeric, menus, expected = set(), set(), []
            for part in (src, dst):
                for _ in range(40):
                    low = rng.randrange(32)
                    menu = rng.choice((True, False))
                    part.append(sample((rng.getrandbits(16) << 16) + low, menu))
                    if part is src:
                        (menus if menu else numeric).add(low)
                    elif not menu:
                        expected.append(low)
            actual = exposure(src, dst)
            initial = overlap(src, dst, lambda _: None)["families"]["execute"]
            self.assertEqual(actual["train_numeric_hits"]["rows"], initial["coarse"])
            self.assertEqual(actual["train_menu_only_hits"]["rows"],
                             sum(w in menus - numeric for w in expected))
            self.assertEqual(actual["any_exposure"]["distinct"],
                             len(set(expected) & (menus | numeric)))


if __name__ == "__main__":
    unittest.main()
