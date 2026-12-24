import contextlib
import sys
from types import SimpleNamespace
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import native_runner as n

class ManifestTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.payloads={"exe":b"executable","model":b"model","projector":b"projector"}
        self.assets={}
        self.rows={}
        for k,raw in self.payloads.items():
            f=self.root/(k+".bin")
            f.write_bytes(raw)
            sha=hashlib.sha256(raw).hexdigest()
            self.assets[k]=(f.name,len(raw),sha)
            self.rows[k]={"relative":f.name,"bytes":len(raw),"sha256":sha,"mtime_ns":f.stat().st_mtime_ns}
        self.p=patch.object(n,"ASSETS",self.assets);self.p.start();self.addCleanup(self.p.stop)
        self.write()
    def write(self):
        (self.root/n.MANIFEST).write_text(json.dumps(self.rows))
    def test_pins(self):
        self.assertEqual(set(n.verified_paths(self.root,full=True)),set(self.assets))
    def test_modified_bytes(self):
        f=self.root/"exe.bin";f.write_bytes(b"EXEcutable");self.rows["exe"]["mtime_ns"]=f.stat().st_mtime_ns
        self.write()
        with self.assertRaises(ValueError):n.verified_paths(self.root)
    def test_traversal_and_extra_fields(self):
        self.rows["exe"]["relative"]="../exe.bin";self.write()
        with self.assertRaises(ValueError):n.verified_paths(self.root)
        self.rows["exe"]["relative"]="exe.bin";self.rows["exe"]["extra"]=4;self.write()
        with self.assertRaises(ValueError):n.verified_paths(self.root)
    def test_mtime_changed_fails_closed(self):
        self.rows["model"]["mtime_ns"]-=1;self.write()
        with self.assertRaises(ValueError):n.verified_paths(self.root)
    def test_busy_lease_short_circuits_before_assets(self):
        class Deferred(RuntimeError):pass
        @contextlib.contextmanager
        def lock(_):
            raise OSError("busy")
            yield
        modules={"oracle_priority":SimpleNamespace(infer=lambda *args: self.fail("infer called"),
                                                    Deferred=Deferred,lock=lock),
                 "fusion_v11":SimpleNamespace(idle=lambda: True),
                 "psutil":SimpleNamespace()}
        before=list(sys.path)
        try:
            with patch.dict(sys.modules,modules),patch.object(n,"verified_paths",side_effect=AssertionError("asset read")):
                run=n.make_native(self.root,self.root)
                result=run(b"synthetic")
                self.assertEqual(result["deferred_reason"],"lease_unavailable")
                self.assertFalse(result["attempted"])
        finally:
            sys.path[:]=before
if __name__=="__main__":unittest.main()
