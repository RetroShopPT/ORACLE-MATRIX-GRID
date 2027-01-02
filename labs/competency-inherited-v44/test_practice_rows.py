import json
import os
from pathlib import Path
import random
import subprocess
import tempfile
import unittest

import bench_practice_rows as bench
from practice_rows import checked_practice_snapshot, destination


class PracticeTests(unittest.TestCase):
    def setUp(self):
        self.raw, self.streams, self.pins, self.digests = bench.fixture()

    def check(self):
        return checked_practice_snapshot(self.raw, self.streams, self.pins, self.digests)

    def test_incorrect_labels(self):
        self.assertEqual(bench.score(bench.baseline), dict(m68k=0, arm64=0, intact_rows=60))
        self.assertEqual(bench.score(bench.candidate), dict(m68k=30, arm64=30, intact_rows=60))

    def test_original_snapshot_preserved(self):
        self.assertEqual(self.check(), bench.baseline(*bench.fixture()))
        self.raw["m68k"] = b"\xef\xbb\xbf" + self.raw["m68k"]
        with self.assertRaisesRegex(ValueError, "file mismatch"):
            self.check()
        self.digests["m68k"] = bench.digest(self.raw["m68k"])
        self.assertEqual(len(self.check()["practice"]), 60)

    def test_invalid_raw_even_with_matching_digest(self):
        for name in self.raw:
            original = self.raw[name]
            for change in (
                lambda p: p.update(domain="other"),
                lambda p: p.update(practice_only=1),
                lambda p: p.update(seed=False),
                lambda p: p["rows"].pop(),
                lambda p: p["rows"].reverse(),
                lambda p: p["rows"][0].update(operand_bits=8.0),
                lambda p: p["rows"][0].update(answer=0),
                lambda p: p["rows"][0].update(prompt="unknown"),
                lambda p: p["rows"][0].update(prompt=p["rows"][0]["prompt"].replace("255", "256")),
            ):
                pack = json.loads(original)
                change(pack)
                self.raw[name] = bench.encode(pack)
                self.digests[name] = bench.digest(self.raw[name])
                with self.assertRaises(ValueError):
                    self.check()
            self.raw[name] = original
            self.digests[name] = bench.digest(original)

    def test_duplicate_fields_and_malformed_files(self):
        for raw in (b'{"domain":"x",' + self.raw["m68k"][1:],
                    self.raw["m68k"].replace(b'"prompt":', b'"prompt":"hidden","prompt":', 1),
                    b"\xff", b"[]" + b" " * 65536, b"[" * 2000):
            self.raw["m68k"] = raw
            self.digests["m68k"] = bench.digest(raw)
            with self.assertRaises(ValueError) as error:
                self.check()
            self.assertNotIn("hidden", str(error.exception))

    def test_pin_matching_reordered_or_truncated_projections(self):
        for keys in (self.streams["practice"][::-1], self.streams["practice"][:-1]):
            self.streams["practice"] = keys
            self.pins["practice"] = (len(keys), bench.digest(bench.encode(["practice", keys])))
            with self.assertRaisesRegex(ValueError, "practice (projection|count) mismatch"):
                self.check()

    def test_other_sources_still_checked(self):
        self.streams["legacy"].append(None)
        with self.assertRaises(ValueError):
            self.check()

    def test_missing_domain(self):
        for d in (self.raw, self.digests):
            val = d.pop("arm64")
            with self.assertRaises(ValueError):
                self.check()
            d["arm64"] = val

    def test_bit_serial_witness(self):
        edge = (0, 1, 127, 128, 255, 256, 32767, 32768, 65535, 65536,
                0x7fffffff, 0x80000000, 0xffffffff)
        rng = random.Random(63008)
        pairs = [(x, y) for x in edge for y in edge]
        pairs.extend((rng.getrandbits(32), rng.getrandbits(32)) for _ in range(512))
        cases = [(op, x, y) for op in range(10) for x, y in pairs]
        self.assertEqual(len(set(cases)), 6810)
        source = Path(__file__).with_name("practice_reference.c")
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / ("ref.exe" if os.name == "nt" else "ref")
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra",
                            "-Werror", str(source), "-o", str(exe)], check=True, timeout=20)
            raw = "".join("%d %d %d\n" % c for c in cases).encode()
            output = subprocess.check_output([str(exe)], input=raw, timeout=10)
        values = list(map(int, output.splitlines()))
        self.assertEqual(len(values), len(cases))
        for case, expected in zip(cases, values):
            self.assertEqual(destination(*case), expected, case)
