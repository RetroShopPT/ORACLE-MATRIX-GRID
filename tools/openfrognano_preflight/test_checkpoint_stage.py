"""Compare identical ZIPs after interruption; never use external code."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from checkpoint_stage import fingerprint, run_checkpoint
from local_stage import run_local
from resumable_runtime import Deferred
from test_stage_runtime import make, pin


class CheckpointTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.blob = make([("bin/a.dll", b"a"*4096), ("bin/b.dll", b"b"*2048),
                          ("bin/c.dll", b"c"*1024)])
        self.pins = (pin(self.blob),)

    def profile(self, name):
        p = self.root/name
        p.mkdir()
        (p/self.pins[0].name).write_bytes(self.blob)
        return p

    def interrupt(self, p, run, stats=None):
        opened = []
        allowed = True
        original = zipfile.ZipFile.open
        def opener(self, name, *args, **kwargs):
            nonlocal allowed
            filename = name.filename if isinstance(name, zipfile.ZipInfo) else name
            opened.append(filename)
            if filename == "bin/b.dll":
                allowed = False
            return original(self, name, *args, **kwargs)
        with patch.object(zipfile.ZipFile, "open", opener):
            with self.assertRaises((Deferred, RuntimeError)):
                if stats is None:
                    run(p, lambda: allowed, self.pins)
                else:
                    run(p, lambda: allowed, self.pins, stats)
        self.assertFalse((p/"runtime-b13368").exists())
        self.assertFalse((p/"runtime-stage.lock").exists())
        return opened

    def test_comparison_resume(self):
        b, c = self.profile("baseline"), self.profile("candidate")
        self.interrupt(b, run_local)
        stats = {}
        self.interrupt(c, run_checkpoint, stats)
        self.assertEqual(stats["new_entries"], 1)
        self.assertEqual(stats["new_bytes"], 4096)
        opened = []
        original = zipfile.ZipFile.open
        def opener(self, name, *args, **kwargs):
            opened.append(name.filename if isinstance(name, zipfile.ZipInfo) else name)
            return original(self, name, *args, **kwargs)
        with patch.object(zipfile.ZipFile, "open", opener):
            baseline = run_local(b, lambda: True, self.pins)
            old_open = opened[:]
            opened.clear()
            candidate = run_checkpoint(c, lambda: True, self.pins)
        self.assertEqual(old_open, ["bin/a.dll", "bin/b.dll", "bin/c.dll"])
        self.assertEqual(opened, ["bin/b.dll", "bin/c.dll"])
        self.assertEqual(candidate["reused_bytes"], 4096)
        self.assertEqual(candidate["new_bytes"], 3072)
        self.assertEqual(candidate["files"], baseline["files"])
        for f in old_open:
            self.assertEqual((b/"runtime-b13368"/f).read_bytes(),
                             (c/"runtime-b13368"/f).read_bytes())
        self.assertFalse((c/("runtime-checkpoints-"+fingerprint(self.pins))).exists())
        print("resume decompression baseline=7168 candidate=3072 reused=4096")

    def test_corrupted_payload_and_record_fail_closed(self):
        for kind in ("payload", "record.json"):
            p = self.profile(kind.replace(".", "_"))
            self.interrupt(p, run_checkpoint, {})
            entry = p/("runtime-checkpoints-"+fingerprint(self.pins))/"00000"/kind
            data = entry.read_bytes()
            entry.write_bytes(data[:-1]+bytes([data[-1]^1]))
            with self.assertRaises(ValueError):
                run_checkpoint(p, lambda: True, self.pins)
            self.assertFalse((p/"runtime-b13368").exists())
            self.assertTrue(entry.exists())

    def test_source_reverification_and_unknown_cache(self):
        p = self.profile("source")
        self.interrupt(p, run_checkpoint, {})
        source = p/self.pins[0].name
        source.write_bytes(self.blob[:-1]+bytes([self.blob[-1]^1]))
        with self.assertRaises(ValueError):
            run_checkpoint(p, lambda: True, self.pins)
        source.write_bytes(self.blob)
        cache = p/("runtime-checkpoints-"+fingerprint(self.pins))
        (cache/"unknown").mkdir()
        with self.assertRaises(ValueError):
            run_checkpoint(p, lambda: True, self.pins)
        self.assertTrue((cache/"unknown").is_dir())

    def test_small_entries_first_keep_original_plan_index(self):
        p = self.profile("size_order")
        # Use the production ordering with a tiny threshold for the fixture.
        # The first archive member is largest; complete the smaller members
        # before the gate closes on the large one.
        original = zipfile.ZipFile.open
        allowed = True
        def opener(self, name, *args, **kwargs):
            nonlocal allowed
            filename = name.filename if isinstance(name, zipfile.ZipInfo) else name
            if filename == "bin/a.dll":
                allowed = False
            return original(self, name, *args, **kwargs)
        stats = {}
        with patch("checkpoint_stage.SMALL_ENTRY_LIMIT", 3072), patch.object(
                zipfile.ZipFile, "open", opener):
            with self.assertRaises(Deferred):
                run_checkpoint(p, lambda: allowed, self.pins, stats)
        self.assertEqual(stats["new_entries"], 2)
        self.assertEqual(stats["new_bytes"], 3072)
        cache = p/("runtime-checkpoints-"+fingerprint(self.pins))
        self.assertEqual({q.name for q in cache.iterdir()}, {"00001", "00002"})
        # Resume without the ordering override: plan indices must stay stable.
        result = run_checkpoint(p, lambda: True, self.pins)
        self.assertEqual(result["reused_entries"], 2)
        self.assertEqual(result["new_entries"], 1)
        self.assertEqual((p/"runtime-b13368/bin/a.dll").read_bytes(), b"a"*4096)

    def test_existing_owner_and_final_preserved(self):
        p = self.profile("owner")
        lock = p/"runtime-stage.lock"
        lock.mkdir()
        with self.assertRaises(FileExistsError):
            run_checkpoint(p, lambda: True, self.pins)
        self.assertTrue(lock.is_dir())
        lock.rmdir()
        stage = run_checkpoint(p, lambda: True, self.pins)
        self.assertFalse(stage["runtime_executed"])
        with self.assertRaises(FileExistsError):
            run_checkpoint(p, lambda: True, self.pins)
        self.assertEqual((p/"runtime-b13368/bin/a.dll").read_bytes(), b"a"*4096)

    def test_collision_and_gate_loss_before_publish(self):
        p = self.profile("collision")
        blob = make([("a.dll", b"a"), ("A.dll", b"x")])
        (p/"conflict.zip").write_bytes(blob)
        with self.assertRaises(ValueError):
            run_checkpoint(p, lambda: True, (pin(blob, "conflict.zip"),))
        q = self.profile("final")
        import os
        link = os.link
        allowed = True
        def block_after_link(a, b):
            nonlocal allowed
            link(a, b)
            allowed = False
        with patch("checkpoint_stage.os.link", side_effect=block_after_link):
            with self.assertRaises(Deferred):
                run_checkpoint(q, lambda: allowed, self.pins)
        self.assertFalse((q/"runtime-b13368").exists())
        res = run_checkpoint(q, lambda: True, self.pins)
        self.assertEqual(res["reused_entries"], 3)
        self.assertEqual(res["new_entries"], 0)


if __name__ == "__main__":
    unittest.main()
