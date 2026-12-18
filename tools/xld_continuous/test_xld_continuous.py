import contextlib,datetime as dt,tempfile,unittest,sqlite3
from pathlib import Path
from xld_continuous import samples,train,tick,connect,status
class ContinuousTests(unittest.TestCase):
 def setUp(self):
    self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
    with contextlib.closing(connect(self.root)) as c, c:c.execute("UPDATE settings SET mode='running'")
 def tearDown(self):self.tmp.cleanup()
 def test_disjoint(self):
    t,v,a=samples("carry",1);self.assertEqual(len(set(x[0] for x in t+v+a)),len(t+v+a))
 def test_actual_learning(self):
    _,r=train("carry",1,[0.,0.,0.]);self.assertTrue(r["accepted_experimental"]);self.assertFalse(r["production_promoted"])
 def test_persistent_and_cooldown(self):
    now=dt.datetime(2026,12,18,1,tzinfo=dt.timezone.utc)
    r=tick(self.root,check=lambda _:None,now=now);self.assertEqual(r["status"],"experimental_checkpoint_accepted")
    self.assertEqual(tick(self.root,check=lambda _:None,now=now)["status"],"cooldown")
    self.assertEqual(status(self.root)["checkpoints"][0]["revision"],1)
 def test_blocked(self):
    self.assertEqual(tick(self.root,check=lambda _:"busy")["status"],"deferred")
    self.assertFalse(status(self.root)["checkpoints"])
 def test_interrupt_pauses(self):
    with contextlib.closing(connect(self.root)) as c, c:c.execute("UPDATE settings SET last_status='running'")
    self.assertEqual(tick(self.root,check=lambda _:None)["status"],"interrupted_review")
 def test_daily_cap(self):
    with contextlib.closing(connect(self.root)) as c, c:c.execute("UPDATE settings SET day='2026-12-18',daily=4")
    self.assertEqual(tick(self.root,check=lambda _:None,now=dt.datetime(2026,12,18,tzinfo=dt.timezone.utc))["status"],"cooldown")

 def test_reject_preserves_checkpoint(self):
    now=dt.datetime(2026,12,18,1,tzinfo=dt.timezone.utc)
    self.assertEqual(tick(self.root,check=lambda _:None,now=now)["status"],"experimental_checkpoint_accepted")
    with contextlib.closing(connect(self.root)) as c, c:c.execute("UPDATE settings SET attempts=2")
    def reject(task,attempt,w):
        return [99.,99.,99.],dict(accepted_experimental=False,production_promoted=False)
    self.assertEqual(tick(self.root,check=lambda _:None,now=now+dt.timedelta(hours=1),trainer=reject)["status"],"no_improvement")
    self.assertEqual(status(self.root)["checkpoints"][0]["revision"],1)
