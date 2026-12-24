import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from evaluation_window import Window, training_should_defer, evaluation_authorized
from bench_evaluation_window import simulate, measure, FIRST, TARGET, HORIZON


def independent_reference(phase, duration, trainers, cooperative):
    # Event-based independent implementation: generate arrivals, sort by time,
    # and keep explicit occupied intervals. Unlike simulate, not tick-based.
    events = [(t, 0) for i in range(trainers)
              for t in range((phase + i*17) % 60, HORIZON, 60)]
    events += [(FIRST, 1), (TARGET, 1)]
    busy = []
    first_failed = False
    completed = False
    skip = 0
    for t, kind in sorted(events):
        occupied = any(a <= t < b for a,b,_ in busy)
        if kind == 0:
            if occupied:
                continue
            if cooperative and first_failed and FIRST <= t <= TARGET+5 and not completed:
                skip += 1
            else:
                busy.append((t,t+duration,"train"))
        elif t == FIRST:
            first_failed = occupied
            if not occupied:
                busy.append((t,t+30,"eval"))
        elif first_failed and not occupied:
            completed = True
            busy.append((t,t+30,"eval"))
    return first_failed, completed, sum(k=="train" and b<=HORIZON for _,b,k in busy), skip, busy


class WindowTests(unittest.TestCase):
    def setUp(self):
        self.w = Window("request-A", "boot-A", 300, 600)

    def check(self, now, **kwargs):
        params = dict(epoch="boot-A", gates_clear=True, lease_held=True)
        params.update(kwargs)
        return training_should_defer(self.w, now=now, **params)

    def test_expiry_and_target(self):
        for now in (299, 606, 99999):
            self.assertFalse(self.check(now))
        for now in (300, 301, 599, 600, 605):
            self.assertTrue(self.check(now))
        for now in (299, 599, 606):
            self.assertFalse(evaluation_authorized(self.w, now=now, epoch="boot-A", gates_clear=True, lease_held=True))
        for now in (600, 605):
            self.assertTrue(evaluation_authorized(self.w, now=now, epoch="boot-A", gates_clear=True, lease_held=True))

    def test_invalid_requests(self):
        for w in (None, Window("", "boot-A", 300, 600),
                  Window("bad/id", "boot-A", 300, 600),
                  Window("id", "boot-A", 300, 601),
                  Window("id", "boot-A", 300, 300),
                  Window("id", "boot-A", -1, 200),
                  Window("id", "boot-A", True, 200),
                  Window("id", "boot-A", 300, float("inf"))):
            with self.subTest(w=w):
                self.assertFalse(training_should_defer(w, now=400, epoch="boot-A", gates_clear=True, lease_held=True))
                self.assertFalse(evaluation_authorized(w, now=600, epoch="boot-A", gates_clear=True, lease_held=True))

    def test_gates_epoch_consumed_cancelled(self):
        for kw in (dict(gates_clear=False), dict(gates_clear=1), dict(epoch="boot-B"),
                   dict(cancelled=True), dict(consumed=True)):
            self.assertFalse(self.check(600, **kw))
            params=dict(epoch="boot-A", gates_clear=True, lease_held=True)
            params.update(kw)
            self.assertFalse(evaluation_authorized(self.w, now=600, **params))
        self.assertFalse(self.check(True))
        with self.assertRaises(ValueError):
            self.check(600, lease_held=False)
        self.assertFalse(evaluation_authorized(self.w, now=600, epoch="boot-A", gates_clear=True, lease_held=False))

    def test_paired_model_independent_reference(self):
        for trainers in (1,2):
            for duration in (29,59,61,89,119,179,239,299,301,599):
                for phase in range(60):
                    for mode in (False,True):
                        s=simulate(phase,duration,cooperative=mode,trainers=trainers)
                        self.assertEqual((s["first_blocked"],s["target_success"],s["completed_train"],
                                          s["skipped"],s["intervals"]),
                                         independent_reference(phase,duration,trainers,mode))

    def test_cancel_expiry_and_nonpreemption(self):
        for cancel in (301,360,599,600):
            s=simulate(0,89,cooperative=True,cancellation=cancel)
            self.assertFalse(s["target_success"])
            self.assertTrue(any(t>=cancel and k=="train" for t,e,k in s["intervals"]))
        s=simulate(0,599,cooperative=True)
        self.assertTrue(s["first_blocked"])
        self.assertEqual(s["intervals"][0],(0,599,"train"))
        # Long active batch is never stopped and can miss the target.
        s=simulate(20,599,cooperative=True)
        self.assertFalse(s["target_success"])
        self.assertEqual(s["intervals"][0],(20,619,"train"))
        self.assertTrue(any(t>605 and k=="train" for t,e,k in s["intervals"]))
        s=simulate(0,89,cooperative=True,gate_off=(590,660))
        self.assertFalse(s["target_success"])
        self.assertFalse(any(590<=t<660 for t,e,k in s["intervals"]))

    @unittest.skipUnless(os.name=="posix", "POSIX sandbox witness only")
    def test_real_os_lock_no_preemption_and_crash_release(self):
        # Isolated temp inode, no production lock; subprocess dies while holding
        # it. OS releases it; no deletion/recreation, no simultaneous ownership.
        import fcntl
        import select
        code=("import sys,fcntl; f=open(sys.argv[1],'r+b'); "
              "fcntl.flock(f,fcntl.LOCK_EX); print('held',flush=True); sys.stdin.read()")
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"synthetic.lock";p.write_bytes(b"0");inode=p.stat().st_ino
            child=subprocess.Popen([sys.executable,"-c",code,str(p)],
                                   stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
            try:
                self.assertTrue(select.select([child.stdout], [], [], 5)[0], "child readiness timeout")
                self.assertEqual(child.stdout.readline().strip(),"held")
                with p.open("r+b") as f:
                    with self.assertRaises(BlockingIOError):
                        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
                child.kill();child.wait(timeout=5)
                with p.open("r+b") as f:
                    fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
                    self.assertTrue(self.check(420))
                    fcntl.flock(f,fcntl.LOCK_UN)
                with p.open("r+b") as f:
                    fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
                    self.assertTrue(evaluation_authorized(self.w, now=600, epoch="boot-A",gates_clear=True,lease_held=True))
                    self.assertFalse(self.check(606))
                self.assertEqual(p.stat().st_ino,inode)
            finally:
                if child.poll() is None:child.kill();child.wait(timeout=5)
                child.stdin.close();child.stdout.close()


if __name__ == "__main__":
    unittest.main()
