import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import source_bytes
from source_bytes import verify_set, verify_official, inspect_metadata, same_open_identity

DATA = {"small.json": b'{"a":1}', "model.safetensors": b"0123456789"}
PINS = {name: (len(data), "sha256", hashlib.sha256(data).hexdigest())
        for name, data in DATA.items()}
PINS["small.json"] = (len(DATA["small.json"]), "git-blob-sha1",
                      hashlib.sha1(b"blob 7\0" + DATA["small.json"]).hexdigest())

def setup(root):
    for name, data in DATA.items():
        (root/name).write_bytes(data)

def baseline(root, pins):
    return all((root/name).is_file() and (root/name).stat().st_size == pin[0]
               for name, pin in pins.items())

class SourceBytesTest(unittest.TestCase):
    def test_comparison(self):
        old = new = total = 0
        cases = ["valid","same_size_git","same_size_sha","missing","extra","short","long",
                 "directory","wrong_hash_git","wrong_hash_sha","gate_before","gate_during","hardlink","change_after_file"]
        for case in cases:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)/"source"; root.mkdir(); setup(root)
                pins = dict(PINS)
                ticks = [0]
                def allowed():
                    ticks[0] += 1
                    return case != "gate_before" and not (case == "gate_during" and ticks[0] > 4)
                if case == "same_size_git": (root/"small.json").write_bytes(b'{"a":2}')
                if case == "same_size_sha": (root/"model.safetensors").write_bytes(b"0123456788")
                if case == "missing": (root/"small.json").unlink()
                if case == "extra": (root/"modeling.py").write_text("pass")
                if case == "short": (root/"small.json").write_bytes(b"")
                if case == "long": (root/"small.json").write_bytes(b"x"*8)
                if case == "directory":
                    (root/"small.json").unlink(); (root/"small.json").mkdir()
                if case == "wrong_hash_git": pins["small.json"] = (7,"git-blob-sha1","0"*40)
                if case == "wrong_hash_sha": pins["model.safetensors"] = (10,"sha256","0"*64)
                if case == "hardlink": os.link(root/"small.json", Path(tmp)/"outside")
                expected = case == "valid"
                old += baseline(root,pins) == expected
                real_verify=source_bytes.verify_file
                def mutate_after_file(*args):
                    count=real_verify(*args)
                    if case == "change_after_file" and args[1]=="model.safetensors":
                        (root/"model.safetensors").write_bytes(b"0123456788")
                    return count
                try:
                    with patch("source_bytes.verify_file",side_effect=mutate_after_file):
                        verify_set(root,pins,allowed)
                    result=True
                except (ValueError,OSError): result=False
                self.assertEqual(result,expected)
                new += result == expected; total += 1
        print(f"source snapshot: baseline={old}/{total} candidate={new}/{total}")
    @unittest.skipUnless(os.name=="nt","native Windows sharing test")
    def test_native_guard_denies_rewrite_and_rename(self):
        from source_bytes import source_guard
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); setup(root)
            path=root/"model.safetensors"
            with source_guard(root,PINS,lambda:True):
                self.assertEqual(path.read_bytes(),DATA[path.name])
                with self.assertRaises(OSError): path.write_bytes(b"0123456788")
                with self.assertRaises(OSError): path.rename(root/"other")
                with self.assertRaises(OSError): path.unlink()
                with self.assertRaises(OSError): root.rename(root.with_name(root.name+"-other"))
            path.write_bytes(b"0123456788")
            self.assertEqual(path.read_bytes(),b"0123456788")

    @unittest.skipUnless(os.name=="nt","native Windows sharing test")
    def test_existing_writer_and_partial_acquisition_release(self):
        from source_bytes import source_guard
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); setup(root)
            # Sorted model first, small second: failing second must unwind first.
            with (root/"small.json").open("r+b"):
                with self.assertRaises(OSError):
                    with source_guard(root,PINS,lambda:True): self.fail("writer admitted")
                (root/"model.safetensors").write_bytes(DATA["model.safetensors"])
            with source_guard(root,PINS,lambda:True):
                self.assertEqual((root/"small.json").read_bytes(),DATA["small.json"])

    @unittest.skipUnless(os.name=="nt","native Windows sharing test")
    def test_same_size_and_restored_mtime_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); setup(root)
            path=root/"model.safetensors"; original=path.stat()
            actual=source_bytes.verify_file
            def change(*args):
                result=actual(*args)
                if args[1]==path.name:
                    path.write_bytes(b"0123456788")
                    os.utime(path,ns=(original.st_atime_ns,original.st_mtime_ns))
                return result
            with patch("source_bytes.verify_file",side_effect=change):
                with self.assertRaises(OSError):
                    verify_set(root,PINS,lambda:True)
            self.assertEqual(path.read_bytes(),DATA[path.name])

    def test_guard_rejects_traversal_before_open(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                verify_set(Path(tmp),{"../outside":PINS["small.json"]},lambda:True)

    def test_cross_api_windows_ctime(self):
        from types import SimpleNamespace
        value = dict(st_dev=1, st_ino=2, st_size=3, st_mtime_ns=4, st_ctime_ns=5,
                     st_mode=33188, st_nlink=1, st_file_attributes=32)
        path = SimpleNamespace(**value)
        handle = SimpleNamespace(**{**value,"st_ctime_ns":6})
        self.assertTrue(same_open_identity(path,handle,windows=True))
        self.assertFalse(same_open_identity(path,handle,windows=False))
        self.assertFalse(same_open_identity(path,SimpleNamespace(**{**value,"st_ino":9}),windows=True))
        self.assertFalse(same_open_identity(path,SimpleNamespace(**{**value,"st_mtime_ns":9}),windows=True))
    def test_subset_never_complete(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); setup(root)
            with self.assertRaises(ValueError): verify_official(root, lambda:True)
    def test_metadata(self):
        from source_lineage import PINS as official
        shards=[n for n in official if n.endswith(".safetensors")]
        config={"architectures":["Qwen3_5ForConditionalGeneration"],"text_config":{}}
        index={"weight_map":{"tensor.a":shards[0],"tensor.b":shards[1]}}
        self.assertEqual(inspect_metadata(json.dumps(config),json.dumps(index))["shards_referenced"],2)
        for cfg,idx in [
            ({**config,"auto_map":{}},index),
            ({**config,"text_config":{"auto_map":{}}},index),
            ({**config,"architectures":["Other"]},index),
            (config,{"weight_map":{"x":"../weights"}}),
            (config,{"weight_map":{"x":shards[0]}}),
            (config,{"weight_map":{"x":[]}}),
        ]:
            with self.assertRaises(ValueError):
                inspect_metadata(json.dumps(cfg),json.dumps(idx))
        with self.assertRaises(ValueError):
            inspect_metadata('{"architectures":[],"architectures":[]}',json.dumps(index))

if __name__ == "__main__":
    unittest.main()
