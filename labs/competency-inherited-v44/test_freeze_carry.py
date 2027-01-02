"""Synthetic ADD.B probes only. No project examples or model calls."""
import json
import random
import re
import unittest

from freeze_selection import choose_holdout

CARRY = ("m68k", "add.b-c")
SOURCES = ("lineage", "practice", "earlier", "bank", "root", "extra")


def question(op, x, y):
    if op == 0:  # synthetic slot, not a curriculum operation number
        prompt = f"MC68000: ADD.B D1,D0. D0={x}, D1={y}. Carry bit C?"
        return dict(prompt=prompt, answer=str(((x % 256) + (y % 256)) // 256))
    return dict(prompt=f"control {op} {x} {y}", answer=str(x))


def project(row):
    text = row["prompt"]
    m = re.fullmatch(r"MC68000: ADD\.B D1,D0\. D0=(\d+), D1=(\d+)\. Carry bit C\?", text)
    if m:
        return CARRY + tuple(int(v) & 255 for v in m.groups())
    if text.startswith("control "):
        return tuple(map(int, text.split()[1:]))
    return None


def first(seed):
    rng = random.Random(seed)
    return rng.getrandbits(32), rng.getrandbits(32)


def swapped(x, y):
    return y ^ 0x5A5A0000, x ^ 0xA5A50000


def select(seed, source=None, *, projection=project, draw=question, old=None,
           probe=None):
    if old is None:
        old = [(1 + i % 9, i, 50) for i in range(20)]
    if probe is None:
        probe = question(0, *swapped(*first(seed)))
    if source == "root":
        old = [(0, *swapped(*first(seed)))] + old[1:]
    return choose_holdout(
        draw, projection, [probe] if source == "lineage" else [],
        [probe] if source == "practice" else [],
        [probe] if source == "earlier" else [],
        [probe["prompt"]] if source == "bank" else [],
        [question(*c) for c in old], old, seed,
        [projection(probe)] if source == "extra" else [])


def signature(x, y):
    # Independent check on selected coordinates, not on the selector's keys.
    return sorted((x % 256, y % 256))


def scores(projection=project):
    totals = dict.fromkeys(SOURCES, 0)
    controls = 0
    for seed in range(33):
        if seed == 9:  # equal low bytes, tested separately
            continue
        x, y = first(seed)
        if x % 256 == y % 256:
            raise AssertionError("equal-byte fixture")
        for source in (None,) + SOURCES:
            result = select(seed, source, projection=projection)
            cases = result["novel_cases"]
            if [c[0] for c in cases] != [i // 2 for i in range(20)]:
                raise AssertionError("quota changed")
            if source is None:
                controls += cases[0] == (0, x, y)
            else:
                totals[source] += all(signature(a, b) != signature(x, y)
                                      for op, a, b in cases if op == 0)
    return dict(excluded=totals, controls=controls)


class FreezeCarryTests(unittest.TestCase):
    def test_all_sources(self):
        self.assertEqual(scores(), dict(excluded=dict.fromkeys(SOURCES, 32), controls=32))

    def test_equal_byte_control(self):
        x, y = first(9)
        self.assertEqual(x % 256, y % 256)
        self.assertNotEqual(select(9, "practice")["novel_cases"][0], (0, x, y))

    def test_duplicate_within_fresh_draws(self):
        # The first two draws have reversed low bytes in Python 3.12.
        rng = random.Random(34509)
        a, b, c, d = (rng.getrandbits(32) for _ in range(4))
        self.assertEqual(signature(a, b), signature(c, d))
        out = select(34509)
        self.assertEqual(out["novel_cases"][0], (0, a, b))
        self.assertNotIn((0, c, d), out["novel_cases"])

    def test_bank_does_not_imply_training(self):
        old = [(0, 255, 1)] + [(1, i, 0) for i in range(19)]
        out = select(10, "bank", old=old, probe=question(0, 257, 511))
        self.assertEqual(out["regression_cases"], old)

    def test_regression_floor_after_swap(self):
        old = [(0, i, 255) for i in range(20)]
        seen = [question(0, 511, i + 256) for i in range(11)]
        with self.assertRaisesRegex(ValueError, "insufficient uncontaminated"):
            choose_holdout(question, project, seen, [], [], [],
                           [question(*c) for c in old], old, 42)

    def test_no_regression_replacement(self):
        old = [(0, 255, 1)] + [(1, i, 0) for i in range(19)]
        for source in ("lineage", "practice"):
            result = select(10, source, old=old, probe=question(0, 257, 511))
            self.assertEqual(result["regression_cases"], old[1:])
            self.assertEqual(result["old_regression_excluded"], 1)

    def test_duplicate_regression_rejected(self):
        old = [(0, 1, 255), (0, 511, 257)] + [(1, i, 0) for i in range(18)]
        with self.assertRaisesRegex(ValueError, "root regression"):
            select(4, old=old)

    def test_unavailable_quota_rejected(self):
        def draw(op, x, y):
            return question(op, 1, 255) if op == 0 else question(op, x, y)
        with self.assertRaisesRegex(ValueError, "insufficient disjoint"):
            select(1, draw=draw)

    def test_no_merge_by_answer(self):
        x, y = first(4)
        pair = (1, 255) if sum(signature(x, y)) >= 256 else (1, 2)
        self.assertNotEqual(signature(x, y), signature(*pair))
        self.assertEqual(question(0, x, y)["answer"], question(0, *pair)["answer"])
        self.assertEqual(select(4, "practice", probe=question(0, *pair)), select(
            4, "practice", probe=question(0, pair[0] + 256, pair[1])))
        self.assertEqual(select(4, "practice", probe=question(0, *pair))["novel_cases"][0],
                         (0, x, y))

    def test_noncommutative_control(self):
        for family in ("sub.b-c", "add.b-full", "move.b-full", "carry16-in1"):
            def other(row):
                key = project(row)
                return ("m68k", family) + key[2:] if key[:2] == CARRY else key
            for source in SOURCES:
                self.assertEqual(select(3, source, projection=other)["novel_cases"][0],
                                 (0, *first(3)))


if __name__ == "__main__":
    print(json.dumps(scores(), sort_keys=True))
