import contextlib
import hashlib
from pathlib import Path
import subprocess
import tempfile
import unittest
import zipfile

from runtime_probe import inventory, device_result, version_ok, probe
from resumable_runtime import Deferred
from stage_runtime import Pin


class RuntimeProbeTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.runtime = self.root/"runtime-b13368"
        self.runtime.mkdir()
        (self.runtime/"llama-cli.exe").write_bytes(b"synthetic executable")
        (self.runtime/"ggml.dll").write_bytes(b"synthetic library")
        archive = self.root/"test.zip"
        with zipfile.ZipFile(archive, "w") as out:
            for path in self.runtime.iterdir():
                out.write(path, path.name)
        data = archive.read_bytes()
        self.pins = (Pin("test.zip", len(data), hashlib.sha256(data).hexdigest()),)

    def verify(self, allowed=lambda: True):
        return inventory(self.root, allowed, self.pins)

    def test_exact(self):
        self.assertEqual(self.verify()["verified_files"], 2)

    def test_same_size_corruption(self):
        path = self.runtime/"ggml.dll"
        path.write_bytes(b"x"*path.stat().st_size)
        self.assertRaises(ValueError, self.verify)

    def test_extra_and_missing(self):
        extra = self.runtime/"extra.dll"
        extra.write_bytes(b"xx")
        self.assertRaises(ValueError, self.verify)
        extra.unlink()
        (self.runtime/"ggml.dll").unlink()
        self.assertRaises(ValueError, self.verify)

    def test_bad_archive(self):
        p = self.root/"test.zip"
        p.write_bytes(b"x"*p.stat().st_size)
        self.assertRaises(ValueError, self.verify)

    def test_gate_cancel(self):
        self.assertRaises(Deferred, self.verify, lambda: False)

    def test_parsers(self):
        ok = "init\nAvailable devices:\n  CUDA0: Quadro RTX 4000 (7996 MiB, 7200 MiB free)\n"
        self.assertEqual(device_result(ok)["free_mib"], 7200)
        for bad in [ok.replace("CUDA0", "Vulkan0"), ok.replace("7200", "100"),
                    ok.replace("7200", "9999"), ok.replace("4000", "5000"),
                    ok.replace("Available devices:", "init:"),
                    ok+"  CUDA1: other (7996 MiB, 7200 MiB free)\n",
                    "Available devices:\n  (none)\n", ok+ok]:
            with self.subTest(bad=bad):
                self.assertRaises(ValueError, device_result, bad)
        self.assertTrue(version_ok("version: 1.2.0-dev (build 13368, commit 7b923e60a)\n"))
        for bad in ["version: 13367 (abcdef)", "init: 13368",
                    "version: 13368\nversion: 13368"]:
            self.assertFalse(version_ok(bad))

    def test_runner_and_lease(self):
        active = False
        calls = []
        @contextlib.contextmanager
        def lease():
            nonlocal active
            active = True
            try:
                yield
            finally:
                active = False
        def run(args, **kw):
            self.assertTrue(active)
            self.assertEqual(kw["timeout"], 5)
            self.assertEqual(kw["cwd"], self.runtime)
            self.assertEqual(kw["stdin"], subprocess.DEVNULL)
            calls.append(args[1])
            out = "version: 1.2.0-dev (build 13368, commit 7b923e60a)\n" if args[1]=="--version" else "Available devices:\n  CUDA0: Quadro RTX 4000 (7996 MiB, 7200 MiB free)\n"
            return subprocess.CompletedProcess(args, 0, out)
        self.assertEqual(probe(self.runtime, lambda: True, lease, run)["device"], "CUDA0")
        self.assertFalse(active)
        self.assertEqual(calls, ["--version", "--list-devices"])

    def test_timeout_and_bad_return_stop(self):
        for timeout in (True, False):
            calls=[]
            def run(args, **kw):
                calls.append(args)
                if timeout:
                    raise subprocess.TimeoutExpired(args, 5)
                return subprocess.CompletedProcess(args, 1, "version: 13368")
            self.assertRaises(subprocess.TimeoutExpired if timeout else ValueError,
                              probe, self.runtime, lambda: True,
                              contextlib.nullcontext, run)
            self.assertEqual(len(calls), 1)

    def test_lease_denial_and_gate_loss(self):
        def run(*a, **k):
            self.fail("execution without gate")
        @contextlib.contextmanager
        def denied():
            raise OSError("busy")
            yield
        self.assertRaises(OSError, probe, self.runtime, lambda: True, denied, run)
        self.assertRaises(Deferred, probe, self.runtime, lambda: False,
                          contextlib.nullcontext, run)


if __name__ == "__main__":
    unittest.main()
