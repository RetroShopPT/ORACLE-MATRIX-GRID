"""Synthetic file/result tests; crash workers never touch an external path."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
import publish_once as pub

OBJ = {"status": "evaluated", "synthetic": True, "payload": "x" * 32768}
ALT = {"status": "evaluated", "synthetic": True, "payload": "y" * 32768}
DATA = pub.encode(OBJ)


def direct(dst, obj):
    """Reference: direct exclusive open, write, flush and fsync."""
    with dst.open("xb") as stream:
        pub._write_synced(stream, pub.encode(obj))


def child(variant, mode, path):
    dst = Path(path)
    original_write = pub._write_synced
    original_link = os.link

    def crash_write(stream, data):
        if mode == "empty":
            os._exit(73)
        if mode == "prefix":
            stream.write(data[:4096])
            stream.flush()
            os.fsync(stream.fileno())
            os._exit(73)
        original_write(stream, data)
        if mode == "synced":
            os._exit(73)

    def crash_link(src, dst):
        original_link(src, dst)
        os._exit(73)

    if mode == "linked":
        pub.os.link = crash_link
    else:
        pub._write_synced = crash_write
    (direct if variant == "baseline" else pub.publish_json_once)(dst, OBJ)
    os._exit(74)  # fault injector did not execute


def run_child(variant, mode, dst):
    p = subprocess.run([sys.executable, "-B", str(Path(__file__).resolve()),
                        "--child", variant, mode, str(dst)], timeout=15,
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    if p.returncode != 73:
        raise AssertionError(f"unexpected child exit {p.returncode}")


class TestPublish(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.dst = self.root / "result.json"

    def tearDown(self):
        self.temp.cleanup()

    def test_exact_bytes_and_no_overwrite(self):
        received = pub.publish_json_once(self.dst, OBJ)
        self.assertEqual(self.dst.read_bytes(), DATA)
        self.assertEqual(received, dict(sha256=hashlib.sha256(DATA).hexdigest(),
                                        cleanup_pending=False))
        self.assertEqual(list(self.root.iterdir()), [self.dst])
        with self.assertRaises(FileExistsError):
            pub.publish_json_once(self.dst, ALT)
        self.assertEqual(self.dst.read_bytes(), DATA)
        self.assertEqual(list(self.root.iterdir()), [self.dst])

    def test_existing_corrupt_never_overwritten(self):
        self.dst.write_bytes(b"{")
        with self.assertRaises(FileExistsError):
            pub.publish_json_once(self.dst, OBJ)
        self.assertEqual(self.dst.read_bytes(), b"{")

    def test_budget_and_invalid_json(self):
        for obj, max_bytes in [(OBJ, 256), ({"x": float("nan")}, 1000), (OBJ, True)]:
            with self.assertRaises(ValueError):
                pub.publish_json_once(self.dst, obj, max_bytes=max_bytes)
            self.assertEqual(list(self.root.iterdir()), [])

    def test_link_failure_no_copy_fallback(self):
        with patch.object(pub.os, "link", side_effect=OSError("unsupported")):
            with self.assertRaises(OSError):
                pub.publish_json_once(self.dst, OBJ)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_write_failure_no_final(self):
        with patch.object(pub, "_write_synced", side_effect=OSError("disk")):
            with self.assertRaises(OSError):
                pub.publish_json_once(self.dst, OBJ)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_crash_empty_and_prefix(self):
        for variant in ("baseline", "candidate"):
            for mode in ("empty", "prefix"):
                path = self.root / f"{variant}-{mode}.json"
                run_child(variant, mode, path)
                if variant == "baseline":
                    self.assertTrue(path.exists())
                    with self.assertRaises(json.JSONDecodeError):
                        json.loads(path.read_bytes())
                    with self.assertRaises(FileExistsError):
                        direct(path, ALT)
                else:
                    self.assertFalse(path.exists())
                    pub.publish_json_once(path, ALT)
                    self.assertEqual(path.read_bytes(), pub.encode(ALT))

    def test_synced_and_linked_crashes(self):
        raw = self.root / "baseline.json"
        run_child("baseline", "synced", raw)
        self.assertEqual(raw.read_bytes(), DATA)
        run_child("candidate", "synced", self.dst)
        self.assertFalse(self.dst.exists())
        pub.publish_json_once(self.dst, OBJ)
        linked = self.root / "after-link.json"
        run_child("candidate", "linked", linked)
        self.assertEqual(linked.read_bytes(), DATA)
        with self.assertRaises(FileExistsError):
            pub.publish_json_once(linked, ALT)
        self.assertEqual(linked.read_bytes(), DATA)

    def test_two_writers(self):
        barrier = threading.Barrier(2)
        outcomes = []
        original_write = pub._write_synced
        def sync(stream, data):
            original_write(stream, data)
            barrier.wait(timeout=5)
        def writer(obj):
            try:
                pub.publish_json_once(self.dst, obj)
                outcomes.append(("won", obj))
            except FileExistsError:
                outcomes.append(("lost", obj))
            except Exception:
                outcomes.append(("error", obj))
        with patch.object(pub, "_write_synced", side_effect=sync):
            threads = [threading.Thread(target=writer, args=(o,)) for o in (OBJ, ALT)]
            for t in threads: t.start()
            for t in threads: t.join(timeout=10)
        self.assertFalse(any(t.is_alive() for t in threads))
        self.assertCountEqual([k for k,_ in outcomes], ["won", "lost"])
        winner = next(o for k,o in outcomes if k=="won")
        self.assertEqual(self.dst.read_bytes(), pub.encode(winner))
        self.assertEqual(list(self.root.iterdir()), [self.dst])

    def test_cleanup_error_after_commit(self):
        # Unlink is deliberately refused; committed file remains valid.
        with patch.object(Path, "unlink", side_effect=PermissionError("busy")):
            receipt=pub.publish_json_once(self.dst, OBJ)
        self.assertTrue(receipt["cleanup_pending"])
        self.assertEqual(self.dst.read_bytes(), DATA)
        self.assertEqual(len(list(self.root.glob("*.pending"))), 1)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--child":
        child(*sys.argv[2:])
    else:
        unittest.main()
