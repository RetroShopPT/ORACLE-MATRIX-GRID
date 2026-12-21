"""Exercise the same patched control path using synthetic adapter files."""
import json
import tempfile
import unittest
from pathlib import Path
from patch_worker import patch_worker

SOURCE = '''from output_diagnostics import diagnose
def run(dest, p, eligible=True, saved=True):
    generation=44
    fingerprint="test"
    prior=None;known_hashes={generation:fingerprint}
    if eligible:
        for p in [p]:
            if p:prior=p.parent/"adapter";break
    if prior:m=PeftModel.from_pretrained(m,prior,is_trainable=True)
    else:m="base"
    report={"adapter_saved":saved,"prior_experimental":prior is not None,"answer":17}
    report_write(dest,"report.json",report);record(dest,"concluido",0);return report
'''
# The real model is a stub here. No GPU or actual training is performed.

class PatchTests(unittest.TestCase):
    def setUp(self):
        import sys
        import types
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)
        self.old=sys.modules.get("output_diagnostics")
        dummy=types.ModuleType("output_diagnostics")
        dummy.diagnose=lambda:None
        sys.modules["output_diagnostics"]=dummy
        self.p=self.root/"continuous-000001"/"report.json"
        self.p.parent.mkdir()
        self.p.write_text("{}")
        self.adapter(self.p.parent)
        self.dest=self.root/"continuous-000002"
        self.dest.mkdir()
        self.adapter(self.dest)

    def tearDown(self):
        import sys
        if self.old is None:
            sys.modules.pop("output_diagnostics",None)
        else:
            sys.modules["output_diagnostics"]=self.old
        self.temp.cleanup()

    def adapter(self, p):
        a=p/"adapter"
        a.mkdir()
        (a/"adapter_model.safetensors").write_bytes(b"synthetic")
        (a/"adapter_config.json").write_text("{}")

    def execute(self, source, eligible, saved):
        class Fake:
            def from_pretrained(self, model, prior, **kw):
                return "adapter"
        # m exists before the selection in the real worker.
        source=source.replace('    generation=44','    m="base"\n    generation=44')
        ns=dict(PeftModel=Fake(),report_write=lambda *a:None,record=lambda *a:None)
        exec(source,ns)
        return ns["run"](self.dest,self.p,eligible,saved)

    def test_same_outputs_for_fresh_inherited_and_rejected(self):
        candidate=patch_worker(SOURCE)
        for eligible in (False,True):
            for saved in (False,True):
                old=self.execute(SOURCE,eligible,saved)
                new=self.execute(candidate,eligible,saved)
                lineage=new.pop("lineage")
                self.assertEqual(old,new)
                self.assertEqual(lineage["mode"],"inherited" if eligible else "fresh")
                self.assertEqual(lineage["artifacts"] is not None,saved)

    def test_capture_failure_is_nonfatal(self):
        (self.p.parent/"adapter"/"adapter_config.json").unlink()
        old=self.execute(SOURCE,True,True)
        new=self.execute(patch_worker(SOURCE),True,True)
        self.assertEqual(new.pop("lineage")["parent"],{"error":"parent_capture_failed"})
        self.assertEqual(old,new)

    def test_already_patched(self):
        with self.assertRaises(ValueError):
            patch_worker(patch_worker(SOURCE))

if __name__=="__main__":
    unittest.main()
