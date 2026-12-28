import tempfile,unittest
from pathlib import Path
from native_pair import run_pair
from prepared_native_pair import prepare_offline,run_prepared_pair

class PreparedTests(unittest.TestCase):
    def setUp(self):
        self.d=tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.root=Path(self.d.name)
    def test_equivalent_both_orders(self):
        for order in ((0,1),(1,0)):
            calls=[0,0]
            def old(): calls[0]+=1
            def new(): calls[1]+=1
            full=run_pair(self.root/f"full{order[0]}",old,order=order)
            path=self.root/f"prep{order[0]}"
            raw,sha=prepare_offline(path)
            got=run_prepared_pair(path,raw,sha,new,order=order)
            for label in ("baseline","candidate"):
                for k in ("pin","tip","summary","guard_calls"):
                    self.assertEqual(full[label][k],got[label][k])
            self.assertLess(calls[1],calls[0])
    def test_bad_pin(self):
        p=self.root/"prep";raw,sha=prepare_offline(p)
        with self.assertRaises(ValueError):run_prepared_pair(p,raw,"0"*64,lambda:None)
    def test_tamper_missing_suffix(self):
        for n,action in enumerate(("tamper","missing","suffix")):
            p=self.root/str(n);raw,sha=prepare_offline(p)
            f=p/"candidate-journal/chunk-0006.json"
            if action=="tamper":f.write_bytes(f.read_bytes()+b" ")
            elif action=="missing":f.unlink()
            else:(f.parent/"chunk-0007.json").write_bytes(b"{}")
            with self.assertRaises(ValueError):run_prepared_pair(p,raw,sha,lambda:None)
            self.assertFalse((p/"baseline-journal/chunk-0007.json").exists())
    def test_interruption_never_reuses(self):
        p=self.root/"prep";raw,sha=prepare_offline(p)
        class Stop(Exception):pass
        def stop(*args):raise Stop
        with self.assertRaises(Stop):run_prepared_pair(p,raw,sha,lambda:None,record=stop)
        self.assertTrue((p/"baseline-journal/chunk-0007.json").exists())
        with self.assertRaises(ValueError):run_prepared_pair(p,raw,sha,lambda:None)
        self.assertFalse((p/"candidate-journal/chunk-0007.json").exists())
