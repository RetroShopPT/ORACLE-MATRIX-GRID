import json,tempfile,unittest,sys
from pathlib import Path
from scheduler import connect,enqueue,eligible,bounded_run
class SchedulerTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory(); self.p=Path(self.t.name); self.db=connect(self.p/"q.db")
    def tearDown(self):
        self.db.close(); self.t.cleanup()
    def test_dependency(self):
        a=enqueue(self.db,"self-test",9); b=enqueue(self.db,"refresh",1,deps=[a])
        self.assertEqual(eligible(self.db)["id"],a)
        with self.db: self.db.execute("UPDATE jobs SET status='succeeded' WHERE id=?",(a,))
        self.assertEqual(eligible(self.db)["id"],b)
    def test_duplicate(self):
        enqueue(self.db,"self-test")
        with self.assertRaises(ValueError): enqueue(self.db,"self-test")
    def test_auto(self):
        with self.assertRaises(ValueError): enqueue(self.db,"swift-test",automatic=True)
        enqueue(self.db,"refresh"); self.assertIsNone(eligible(self.db,auto=True))
    def test_heavy_requires_optin(self):
        enqueue(self.db,"swift-test"); self.assertIsNone(eligible(self.db)); self.assertIsNotNone(eligible(self.db,allow_heavy=True))
    def test_log_cap(self):
        r=bounded_run([sys.executable,"-c","print('x'*2000)"],self.p,self.p/"log",5,100)
        self.assertEqual(r["exit_code"],0); self.assertTrue(r["log_truncated"]); self.assertEqual((self.p/"log").stat().st_size,100)
    def test_timeout(self):
        r=bounded_run([sys.executable,"-c","import time; time.sleep(2)"],self.p,self.p/"log",0.1)
        self.assertEqual(r["exit_code"],124)
    def test_disk_floor_blocks_before_launch(self):
        from unittest.mock import patch
        with patch("scheduler.disk_floor_ok",return_value=False),patch("scheduler.subprocess.Popen") as launch:
            r=bounded_run([sys.executable,"-c","print(1)"],self.p,self.p/"log",5,disk_floor=25)
            self.assertEqual(r["exit_code"],125);self.assertFalse(r["started"]);launch.assert_not_called()
    def test_disk_floor_stops_own_process(self):
        from unittest.mock import patch
        with patch("scheduler.disk_floor_ok",side_effect=[True,False]):
            r=bounded_run([sys.executable,"-c","import time; time.sleep(2)"],self.p,self.p/"log",5,disk_floor=25)
            self.assertEqual(r["exit_code"],125);self.assertTrue(r["disk_floor_reached"])
