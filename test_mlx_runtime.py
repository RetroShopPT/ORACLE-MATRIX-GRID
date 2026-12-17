import hashlib, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
import mlx_runtime as m
class RuntimeTests(unittest.TestCase):
    def test_budget(self):
        with patch.object(m,'available_bytes',return_value=m.BUFFER+100):
            self.assertTrue(m.sufficient(100)); self.assertFalse(m.sufficient(101))
    def test_wheel_verification(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'wheel.whl'
            with zipfile.ZipFile(p,'w') as z:z.writestr('package/a.py','hello')
            info={'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
            self.assertEqual(m.verify_wheel(p,info),5)
            with self.assertRaises(ValueError):m.verify_wheel(p,{**info,'sha256':'0'*64})
            with self.assertRaises(ValueError):m.verify_wheel(p,{**info,'bytes':1})
    def test_traversal(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'wheel.whl'
            with zipfile.ZipFile(p,'w') as z:z.writestr('../escape','x')
            with self.assertRaises(ValueError):m.verify_wheel(p,{'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
    def test_incompatible(self):
        with tempfile.TemporaryDirectory() as d,patch.object(m,'TARGET',Path(d)/'absent'),patch.object(m,'compatible',return_value=False):
            self.assertEqual(m.install()['status'],'incompatible_platform')
    def test_existing_runtime(self):
        with tempfile.TemporaryDirectory() as d,patch.object(m,'TARGET',Path(d)):
            self.assertEqual(m.install()['status'],'existing_runtime_preserved')
