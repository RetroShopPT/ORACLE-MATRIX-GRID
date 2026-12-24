import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from check_native_cli import CASES, USAGE, probe


class ProbeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.exe = self.root / "probe.exe"
        self.exe.write_bytes(b"synthetic executable")
        self.lib = self.root / "runtime"
        self.lib.mkdir()

    def test_exact_arguments_and_streams(self):
        calls = []
        before = os.environ.get("PATH")
        def fake(argv, **kwargs):
            calls.append(tuple(argv[1:]))
            self.assertEqual(kwargs["input"], b"")
            self.assertEqual(kwargs["timeout"], 20)
            self.assertEqual(kwargs["env"]["PATH"].split(os.pathsep)[0], str(self.lib))
            _, _, rc, stream = CASES[len(calls)-1]
            return subprocess.CompletedProcess(argv, rc, USAGE if stream == "stdout" else b"",
                                               USAGE if stream == "stderr" else b"")
        result = probe(self.exe, self.lib, runner=fake)
        self.assertEqual(result["passed"], 5)
        self.assertEqual(calls, [case[1] for case in CASES])
        self.assertEqual(os.environ.get("PATH"), before)
        self.assertFalse(result["model_loaded"])

    def test_missing_loader_fails_closed(self):
        def fake(argv, **kwargs):
            raise OSError("loader failure")
        self.assertEqual(probe(self.exe, self.lib, runner=fake)["passed"], 0)

    def test_wrong_exit_or_stream_fails(self):
        def fake(argv, **kwargs):
            return subprocess.CompletedProcess(argv, 0, b"", USAGE)
        self.assertEqual(probe(self.exe, self.lib, runner=fake)["passed"], 0)

    def test_timeout_not_success(self):
        def fake(argv, **kwargs):
            raise subprocess.TimeoutExpired(argv, 20)
        result = probe(self.exe, self.lib, runner=fake)
        self.assertEqual(result["passed"], 0)
        self.assertEqual(result["cases"][0]["error"], "TimeoutExpired")

    def test_missing_binary_does_not_run(self):
        with self.assertRaises(FileNotFoundError):
            probe(self.root / "absent.exe", self.lib)


if __name__ == "__main__":
    unittest.main()
