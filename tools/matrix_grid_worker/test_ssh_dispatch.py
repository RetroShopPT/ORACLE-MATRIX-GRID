import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
import grid_agent as g
import ssh_dispatch as d
import ssh_probe as w

class Tests(unittest.TestCase):
    def test_strict_envelope(self):
        with tempfile.TemporaryDirectory() as tmp:
            for v in ({"id":"a"*32,"kind":"shell"},{"id":"a"*32,"kind":"hash_probe","command":"ls"}):
                with self.assertRaises(g.Rejected):w.handle(g.canonical(v),Path(tmp))
    def test_result_mismatch(self):
        with self.assertRaises(g.Rejected):d.validate(g.canonical({"id":"b"*32,"kind":"hash_probe","result":{}}),"a"*32,"hash_probe")
    def test_digest(self):
        result={"status":"ok","digest":g.expected("hash_probe"),"elapsed_ms":1}
        self.assertEqual(d.validate(g.canonical({"id":"a"*32,"kind":"hash_probe","result":result}),"a"*32,"hash_probe"),result)
        result["digest"]="f"*64
        with self.assertRaises(g.Rejected):d.validate(g.canonical({"id":"a"*32,"kind":"hash_probe","result":result}),"a"*32,"hash_probe")
    def test_fixed_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"key";p.touch()
            with self.assertRaises(g.Rejected):d.ssh_args("u@8.8.8.8",p,p)
            with self.assertRaises(g.Rejected):d.ssh_args("a;ls@100.64.1.1",p,p)
            self.assertIn("StrictHostKeyChecking=yes",d.ssh_args("u@100.64.1.1",p,p))
    def test_no_resource(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(g,"resource_ok",return_value=False):
            r=w.handle(g.canonical({"id":"a"*32,"kind":"compile_probe"}),Path(tmp))
            self.assertEqual(r["result"]["status"],"blocked")
if __name__=="__main__":unittest.main()
