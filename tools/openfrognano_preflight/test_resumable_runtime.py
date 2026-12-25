"""Synthetic interruption and protocol regression tests, no network."""
import hashlib
import io
from pathlib import Path
import tempfile
import unittest
import zipfile
from unittest.mock import patch

from stage_runtime import Pin, download
from resumable_runtime import Deferred, resume_download, run


class Response(io.BytesIO):
    def __init__(self, data, status=200, headers=None, interrupt_at=None):
        super().__init__(data)
        self.status = status
        self.headers = headers or {}
        self.interrupt_at = interrupt_at
        self.bytes_served = 0
    def geturl(self):
        return "https://release-assets.githubusercontent.com/asset"
    def read(self, n=-1):
        if self.interrupt_at is not None and self.tell() >= self.interrupt_at:
            raise OSError("synthetic transport failure")
        block = super().read(n)
        self.bytes_served += len(block)
        return block


class Opener:
    def __init__(self, response):
        self.response = response
        self.requests = []
    def open(self, request, **kwargs):
        self.requests.append(request)
        return self.response


DATA = b"abcdefghijklmnop"
PIN = Pin("test.zip", len(DATA), hashlib.sha256(DATA).hexdigest())


class ResumeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.dest = self.root / PIN.name
        self.part = self.root / (PIN.name+"."+PIN.sha256+".part")
    def test_interruption_comparison(self):
        # Both receive 8 bytes then the transport fails. The original retries
        # from zero; the resumable downloader preserves 8 and needs 8 more.
        old = Opener(Response(DATA, interrupt_at=8))
        with patch("stage_runtime.CHUNK", 8), patch(
                "stage_runtime.urllib.request.build_opener", return_value=old):
            with self.assertRaises(OSError):
                download(self.root, PIN)
        self.assertEqual(list(self.root.iterdir()), [])
        retry = Opener(Response(DATA))
        with patch("stage_runtime.urllib.request.build_opener", return_value=retry):
            self.assertEqual(download(self.root, PIN).read_bytes(), DATA)
        base_bytes = old.response.bytes_served + retry.response.bytes_served
        self.dest.unlink()
        interrupted = Opener(Response(DATA, interrupt_at=8))
        with patch("resumable_runtime.CHUNK", 8):
            with self.assertRaises(OSError):
                resume_download(self.root, PIN, lambda: True,
                                interrupted)
        self.assertEqual(self.part.read_bytes(), DATA[:8])
        next_op = Opener(Response(DATA[8:], 206, {
            "Content-Range": "bytes 8-15/16", "Content-Length": "8"}))
        self.assertEqual(resume_download(self.root, PIN, lambda: True, next_op)
                         .read_bytes(), DATA)
        self.assertEqual(next_op.requests[0].get_header("Range"), "bytes=8-")
        self.assertFalse(self.part.exists())
        cand_bytes = interrupted.response.bytes_served + next_op.response.bytes_served
        self.assertEqual((base_bytes, cand_bytes), (24, 16))
        print(f"synthetic retransmitted bytes: baseline={base_bytes-len(DATA)} "
              f"candidate={cand_bytes-len(DATA)}; total transferred "
              f"baseline={base_bytes} candidate={cand_bytes}")
    def test_resume_rejects_bad_response(self):
        self.part.write_bytes(DATA[:8])
        cases = [
            Response(DATA, 200),
            Response(DATA[8:], 206, {"Content-Range": "bytes 7-15/16"}),
            Response(DATA[8:], 206, {"Content-Range": "bytes 8-15/17"}),
            Response(DATA[8:], 206, {"Content-Range": "bytes 8-15/16",
                                     "Content-Length": "9"}),
            Response(DATA[8:], 206, {"Content-Range": "bytes 8-15/16",
                                     "Content-Encoding": "gzip"}),
        ]
        for response in cases:
            with self.subTest(headers=response.headers):
                with self.assertRaises(ValueError):
                    resume_download(self.root, PIN, lambda: True, Opener(response))
                self.assertEqual(self.part.read_bytes(), DATA[:8])
                self.assertFalse(self.dest.exists())
    def test_empty_prefix_recovery(self):
        self.part.touch()
        self.assertEqual(resume_download(self.root, PIN, lambda: True,
                                         Opener(Response(DATA))).read_bytes(), DATA)
        self.assertFalse(self.part.exists())
    def test_bad_digest_preserved_not_published(self):
        self.part.write_bytes(b"X"+DATA[1:])
        with self.assertRaises(ValueError):
            resume_download(self.root, PIN, lambda: True, Opener(None))
        self.assertTrue(self.part.exists())
        self.assertFalse(self.dest.exists())
    def test_gate_and_cached_artifact(self):
        with self.assertRaises(Deferred):
            resume_download(self.root, PIN, lambda: False, Opener(None))
        self.assertEqual(list(self.root.iterdir()), [])
        self.dest.write_bytes(DATA)
        op = Opener(None)
        self.assertEqual(resume_download(self.root, PIN, lambda: True, op), self.dest)
        self.assertFalse(op.requests)
        self.dest.write_bytes(b"X"+DATA[1:])
        with self.assertRaises(ValueError):
            resume_download(self.root, PIN, lambda: True, op)
    def test_run_stage_and_lock(self):
        blob = io.BytesIO()
        with zipfile.ZipFile(blob, "w") as archive:
            archive.writestr("bin/synthetic.exe", b"fixture only")
        data = blob.getvalue()
        pin = Pin("test.zip", len(data), hashlib.sha256(data).hexdigest())
        (self.root / "runtime-stage.lock").mkdir()
        with self.assertRaises(FileExistsError):
            run(self.root, lambda: True, (pin,), Opener(None))
        self.assertTrue((self.root / "runtime-stage.lock").exists())
        (self.root / "runtime-stage.lock").rmdir()  # only this test's own lock
        result = run(self.root, lambda: True, (pin,), Opener(Response(data)))
        self.assertEqual(result["files"], 1)
        self.assertFalse(result["runtime_executed"])
        self.assertEqual((self.root / "runtime-b13368/bin/synthetic.exe").read_bytes(),
                         b"fixture only")
        with self.assertRaises(FileExistsError):
            run(self.root, lambda: True, (pin,), Opener(None))
    def test_short_and_overlong(self):
        with self.assertRaises(Deferred):
            resume_download(self.root, PIN, lambda: True, Opener(Response(DATA[:8])))
        self.assertEqual(self.part.read_bytes(), DATA[:8])
        with self.assertRaises(ValueError):
            resume_download(self.root, PIN, lambda: True, Opener(Response(DATA[8:]+b"X",
                            206, {"Content-Range": "bytes 8-15/16"})))
        self.assertFalse(self.dest.exists())


if __name__ == "__main__":
    unittest.main()
