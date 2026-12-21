import contextlib,unittest
from unittest.mock import patch
from pathlib import Path
import independent_eval44 as e

class AdmissionTests(unittest.TestCase):
    def test_waits_until_natural_release(self):
        calls=[]
        @contextlib.contextmanager
        def lock(path):
            calls.append(path)
            if len(calls)<3:raise PermissionError("busy")
            yield
        with patch.object(e,"lock",lock),patch.object(e,"priority"),patch.object(e,"gate"),patch.object(e.time,"sleep"):
            with e.admission(Path("."),wait=3) as (info,_):
                self.assertEqual(info["attempts"],3)
            self.assertEqual(len(calls),3)
    def test_busy_is_bounded(self):
        @contextlib.contextmanager
        def busy(path):raise PermissionError("busy");yield
        with patch.object(e,"lock",busy),patch.object(e,"priority"),patch.object(e,"gate") as gate:
            with self.assertRaisesRegex(e.Deferred,"worker_lock_timeout"):
                with e.admission(Path("."),wait=0):self.fail("entered")
            gate.assert_not_called()
    def test_priority_preempts(self):
        with patch.object(e,"priority",side_effect=e.Deferred("pause_or_interactive_priority")),patch.object(e,"lock") as lock:
            with self.assertRaises(e.Deferred):
                with e.admission(Path("."),wait=3):self.fail("entered")
            lock.assert_not_called()
    def test_guard_releases_lock(self):
        events=[]
        @contextlib.contextmanager
        def lock(path):
            events.append("enter")
            try:yield
            finally:events.append("exit")
        with patch.object(e,"lock",lock),patch.object(e,"priority"),patch.object(e,"gate",side_effect=RuntimeError("busy")):
            with self.assertRaisesRegex(e.Deferred,"initial_resource_gate"):
                with e.admission(Path("."),wait=0):self.fail("entered")
        self.assertEqual(events,["enter","exit"])
    def test_paired_score(self):
        rows=[{"answer":"1"},{"answer":"2"},{"answer":"3"}]
        r=e.aggregate(rows,["1","0","3"],["0","2","3"])
        self.assertEqual((r["baseline"],r["candidate"],r["gains"],r["regressions"]),(2,2,1,1))
if __name__=="__main__":unittest.main()
