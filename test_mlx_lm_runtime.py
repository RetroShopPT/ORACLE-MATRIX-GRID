import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import mlx_lm_runtime as m
class RuntimeTests(unittest.TestCase):
    def test_merge_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); a=root/'a';b=root/'b';a.mkdir();b.mkdir()
            (a/'new').write_text('new');(b/'old').write_text('old')
            m.merge(a,b);self.assertEqual((b/'new').read_text(),'new')
            a.mkdir();(a/'old').write_text('changed')
            with self.assertRaises(ValueError):m.merge(a,b)
            self.assertEqual((b/'old').read_text(),'old')
    def test_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            r=Path(d);a=r/'a';a.symlink_to(r/'other')
            with self.assertRaises(ValueError):m.merge(a,r/'b')
    def test_gate_never_waits_other_project(self):
        g={'allowed':False,'reasons':['Active or unobservable project reservations']}
        with patch.object(m,'guardian',return_value=g),patch.object(m.time,'sleep') as sleep:
            self.assertEqual(m.gate_wait(),g);sleep.assert_not_called()
    def test_metadata_invalid_identity(self):
        with self.assertRaises(ValueError):m.metadata('../bad',{'version':'1'})
    def test_ready_requires_report(self):
        with tempfile.TemporaryDirectory() as d,patch.object(m,'TARGET',Path(d)),patch.object(m,'REPORT',Path(d)/'missing'):
            self.assertFalse(m.ready())
