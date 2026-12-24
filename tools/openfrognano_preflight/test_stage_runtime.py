"""Synthetic archives only; no network, external binaries, or models."""
import hashlib
import io
from pathlib import Path
import stat
import tempfile
import unittest
import warnings
from unittest.mock import patch
import zipfile

from stage_runtime import Pin, checked_url, verify, plan, stage, download


def make(entries):
    b = io.BytesIO()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        with zipfile.ZipFile(b, "w") as z:
            for name, value in entries:
                z.writestr(name.replace("\\", "/") if isinstance(name, str) else name, value)
    raw = b.getvalue()
    # ZipInfo normalizes platform separators on Windows; exercise raw ZIP headers.
    for name, _ in entries:
        if isinstance(name, str) and "\\" in name:
            raw = raw.replace(name.replace("\\", "/").encode(), name.encode())
    return raw


def pin(data, name="one.zip"):
    return Pin(name, len(data), hashlib.sha256(data).hexdigest())


class ArchiveTests(unittest.TestCase):
    def test_comparison(self):
        normal = make([("bin/llama-cli.exe", b"test"), ("lib/a.dll", b"test")])
        evil = [(x, b"x") for x in ("../escape", "/abs", "C:/bad", "a\\b",
                "a/../b", "a//b", "NUL.txt", "a:stream", "a.", "a ",
                "COM1.txt", "LPT².log", "a/<b", "a/./b", "CON .txt", "CONOUT$")]
        link = zipfile.ZipInfo("link")
        link.create_system = 3
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        examples = [(normal, pin(normal), True)]
        changed = bytearray(normal)
        changed[40] ^= 1
        examples.append((bytes(changed), pin(normal), False))
        examples.append((normal[:-1], pin(normal), False))
        for entries in [[x] for x in evil] + [
            [(link, b"target")],
            [("a", b"x"), ("a", b"y")],
            [("A.dll", b"x"), ("a.dll", b"y")],
            [("A/a", b"x"), ("a/b", b"y")],
            [("a", b"x"), ("a/b", b"y")],
        ]:
            blob = make(entries)
            examples.append((blob, pin(blob), False))
        base = candidate = 0
        for data, expected, valid in examples:
            base += (len(data) == expected.size) == valid
            try:
                stream = io.BytesIO(data)
                verify(stream, expected)
                with zipfile.ZipFile(stream) as z:
                    plan([z])
                result = True
            except (ValueError, zipfile.BadZipFile):
                result = False
            candidate += result == valid
        print(f"synthetic archive decisions: size-only={base}/{len(examples)}, "
              f"candidate={candidate}/{len(examples)}")
        self.assertEqual(candidate, len(examples))
        self.assertEqual(base, 2)

    def test_stage_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            a = make([("bin/llama-cli.exe", b"synthetic")])
            b = make([("bin/cudart.dll", b"synthetic")])
            pins = (pin(a), pin(b, "two.zip"))
            (root / pins[0].name).write_bytes(a)
            (root / pins[1].name).write_bytes(b)
            self.assertEqual(stage(root, pins)["files"], 2)
            block = root / "runtime-b13368/bin/llama-cli.exe"
            self.assertEqual(block.read_bytes(), b"synthetic")
            with self.assertRaises(FileExistsError):
                stage(root, pins)
            self.assertEqual(block.read_bytes(), b"synthetic")

    def test_collision_and_gate_no_partial_runtime(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            a = make([("bin/a.dll", b"x")])
            b = make([("bin/A.dll", b"y")])
            pins = (pin(a), pin(b, "two.zip"))
            for p, data in zip(pins, (a, b)):
                (root / p.name).write_bytes(data)
            with self.assertRaises(ValueError):
                stage(root, pins)
            with self.assertRaises(RuntimeError):
                stage(root, pins, allowed=lambda: False)
            self.assertFalse((root / "runtime-b13368").exists())
            self.assertFalse((root / "runtime-stage.lock").exists())
            (root / "runtime-stage.lock").mkdir()
            with self.assertRaises(FileExistsError):
                stage(root, pins)
            self.assertTrue((root / "runtime-stage.lock").exists())

    def test_download_mock_integrity_and_interruption(self):
        class Response(io.BytesIO):
            def geturl(self):
                return "https://release-assets.githubusercontent.com/asset"
        class Opener:
            def __init__(self, data):
                self.data = data
            def open(self, *args, **kwargs):
                return Response(self.data)
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            data = b"synthetic"
            expected = pin(data)
            with self.assertRaises(ValueError):
                stage(root, (expected,), fetch=True)
            with patch("stage_runtime.urllib.request.build_opener",
                       return_value=Opener(b"Xynthetic")):
                with self.assertRaises(ValueError):
                    download(root, expected)
            self.assertEqual(list(root.iterdir()), [])
            with patch("stage_runtime.urllib.request.build_opener",
                       return_value=Opener(data)):
                gate = iter((True, False))
                with self.assertRaises(RuntimeError):
                    download(root, expected, lambda: next(gate))
                self.assertEqual(list(root.iterdir()), [])
                self.assertEqual(download(root, expected).read_bytes(), data)
            with patch("stage_runtime.urllib.request.build_opener",
                       side_effect=AssertionError("verified cache must not redownload")):
                self.assertEqual(download(root, expected).read_bytes(), data)

    def test_limits_and_redirects(self):
        blob = make([("a", b"abcd"), ("b", b"ab")])
        with zipfile.ZipFile(io.BytesIO(blob)) as archive:
            with self.assertRaises(ValueError):
                plan([archive], max_bytes=5)
            with self.assertRaises(ValueError):
                plan([archive], max_entries=1)
        for url in ("http://github.com/a", "https://github.com.evil/a",
                    "https://github.com@evil/a", "https://github.com:444/a",
                    "file:///a", "https://name@github.com/a"):
            with self.assertRaises(ValueError):
                checked_url(url)
        self.assertEqual(checked_url("https://release-assets.githubusercontent.com/a"),
                         "https://release-assets.githubusercontent.com/a")


if __name__ == "__main__":
    unittest.main()
