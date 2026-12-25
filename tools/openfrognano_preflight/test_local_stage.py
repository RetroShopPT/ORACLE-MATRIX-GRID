"""Offline verification and interruption regressions using synthetic ZIPs."""
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from local_stage import run_local
from resumable_runtime import Deferred, run
from stage_runtime import verify
from test_stage_runtime import make, pin


class LocalStageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.a = make([("bin/a.dll", b"x" * 3000)])
        self.b = make([("bin/b.dll", b"y" * 2000)])
        self.pins = (pin(self.a), pin(self.b, "two.zip"))

    def populate(self, root):
        root.mkdir()
        for p, data in zip(self.pins, (self.a, self.b)):
            (root / p.name).write_bytes(data)

    def test_comparison_same_output_and_half_hash_bytes(self):
        base, cand = self.root / "base", self.root / "candidate"
        self.populate(base)
        self.populate(cand)
        calls = []
        def counted(stream, expected):
            verify(stream, expected)
            calls.append(expected.size)
        with patch("resumable_runtime.verify", side_effect=counted):
            result = run(base, lambda: True, self.pins, opener=None)
        with patch("urllib.request.build_opener", side_effect=AssertionError("network forbidden")):
            new = run_local(cand, lambda: True, self.pins)
        self.assertEqual(result["files"], new["files"])
        for p in ("bin/a.dll", "bin/b.dll"):
            self.assertEqual((base/"runtime-b13368"/p).read_bytes(),
                             (cand/"runtime-b13368"/p).read_bytes())
        self.assertEqual(sum(calls), 2 * new["verification_bytes"])
        self.assertEqual(new["verification_bytes"], sum(p.size for p in self.pins))
        print(f"verified bytes baseline={sum(calls)} candidate={new['verification_bytes']}")

    def test_corrupt_missing_and_collision_never_publish(self):
        profile = self.root/"candidate"
        self.populate(profile)
        p = profile/self.pins[1].name
        p.unlink()
        with self.assertRaises(ValueError):
            run_local(profile, lambda: True, self.pins)
        p.write_bytes(self.b[:-1] + bytes([self.b[-1] ^ 1]))
        with self.assertRaises(ValueError):
            run_local(profile, lambda: True, self.pins)
        collision = make([("bin/A.dll", b"z")])
        p.write_bytes(collision)
        with self.assertRaises(ValueError):
            run_local(profile, lambda: True, (self.pins[0], pin(collision, p.name)))
        self.assertFalse((profile/"runtime-b13368").exists())
        self.assertFalse((profile/"runtime-stage.lock").exists())

    def test_gate_loss_during_hash_keeps_source_and_no_publish(self):
        profile = self.root/"candidate"
        self.populate(profile)
        checks = iter((True, True, True, False))
        with patch("stage_runtime.CHUNK", 32):
            with self.assertRaises(Deferred):
                run_local(profile, lambda: next(checks), self.pins)
        self.assertEqual((profile/self.pins[0].name).read_bytes(), self.a)
        self.assertFalse((profile/"runtime-b13368").exists())
        self.assertFalse((profile/"runtime-stage.lock").exists())
        self.assertEqual(run_local(profile, lambda: True, self.pins)["files"], 2)

    def test_existing_owner_and_existing_runtime_preserved(self):
        profile = self.root/"candidate"
        self.populate(profile)
        lock = profile/"runtime-stage.lock"
        lock.mkdir()
        with self.assertRaises(FileExistsError):
            run_local(profile, lambda: True, self.pins)
        self.assertTrue(lock.is_dir())
        lock.rmdir()  # only synthetic lock owned by this test
        result = run_local(profile, lambda: True, self.pins)
        self.assertFalse(result["runtime_executed"])
        with self.assertRaises(FileExistsError):
            run_local(profile, lambda: True, self.pins)
        self.assertEqual((profile/"runtime-b13368/bin/a.dll").read_bytes(), b"x"*3000)

if __name__ == "__main__":
    unittest.main()
