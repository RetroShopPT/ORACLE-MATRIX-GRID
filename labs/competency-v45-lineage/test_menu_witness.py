import os
import random
import shutil
import subprocess
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from menu_witness import WITNESS, signature, select, challenge, measure


def excluded():
    return {tuple(sorted((n+i) % 10 for i in (0, 1, 3, 7))) for n in range(10)}


class TestWitness(unittest.TestCase):
    def test_ties_and_conflicts(self):
        menu = (0, 1, 2, 3)
        self.assertIsNone(select(menu, ((0, 0, 0),)))
        self.assertIsNone(select(menu, ((0, 0, 0), (0, 0, 1))))
        self.assertIsNone(select(menu, ((0, 0, 0), (0, 0, 0))))
        self.assertEqual(select(menu, ((0, 0, 0), (2, 1, 1))), 1)

    def test_menu_integrity(self):
        for menu in ((0, 0, 1, 2), (0, 1), (False, 1, 2, 3), (0, 1, 2, 10)):
            with self.assertRaises(ValueError):
                select(menu, ((0, 0, 0),))
        for bad in ((), ((0, 1),), ((-1, 2, 1),), ((0, True, 0),),
                    ((1, 0, 1.0),), ((0, 0, 2**32),), ((0, 0, 0),)*3):
            with self.assertRaises(ValueError):
                select((0, 1, 2, 3), bad)

    def test_balanced_unseen(self):
        rows = challenge(excluded())
        self.assertEqual(len(set(rows)), 3200)
        self.assertEqual(len(rows), 3200)
        self.assertFalse({tuple(sorted(m)) for m, t in rows} & excluded())
        self.assertEqual(Counter((t, m.index(t)) for m, t in rows),
                         {(t, i): 80 for t in range(10) for i in range(4)})
        self.assertEqual(measure(rows, signature), [[320, 0, 2880], [3200, 0, 0]])

    def test_bad_evidence(self):
        for invalid in (set(), {(0, 1, 2, 10)}, {(False, 1, 2, 3)}):
            with self.assertRaises(ValueError):
                challenge(invalid)
        with self.assertRaises(ValueError):
            measure(challenge(excluded()), lambda x,y: (0,)*10)

    @unittest.skipUnless(shutil.which("cc"), "C11 compiler required")
    def test_c11(self):
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp) / ("ref.exe" if os.name == "nt" else "ref")
            source = Path(__file__).with_name("menu_witness.c")
            subprocess.run(["cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                            str(source), "-o", str(binary)], check=True, timeout=20)
            rng = random.Random(450123)
            edge = [0, 1, 255, 256, 32767, 32768, 65535, 65536, 2**31, 2**32-1]
            pairs = [(x,y) for x in edge for y in edge] + [WITNESS]
            pairs.extend((rng.getrandbits(32), rng.getrandbits(32)) for _ in range(4096))
            data = "".join(f"{x} {y}\n" for x, y in pairs)
            output = subprocess.run([str(binary)], input=data, text=True, timeout=10,
                                    capture_output=True, check=True).stdout.splitlines()
            self.assertEqual(len(output), len(pairs))
            ref = {p: tuple(map(int, line.split())) for p, line in zip(pairs, output)}
            self.assertEqual(len(ref), len(pairs))
            for p, values in ref.items():
                self.assertEqual(signature(*p), values)
            self.assertEqual(measure(challenge(excluded()), lambda x,y: ref[x,y]),
                             [[320, 0, 2880], [3200, 0, 0]])
