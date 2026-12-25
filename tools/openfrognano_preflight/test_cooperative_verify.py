import unittest
from cooperative_verify import CooperativeGate, verify_cooperatively
from runtime_probe import inventory
from resumable_runtime import Deferred
import test_runtime_probe


class Clock:
    def __init__(self): self.t = 0
    def now(self): return self.t
    def sleep(self, seconds): self.t += seconds


class CooperativeVerifyTests(unittest.TestCase):
    def fixture(self):
        f = test_runtime_probe.RuntimeProbeTest()
        f.setUp()
        self.addCleanup(f.doCleanups)
        return f

    def make_gate(self, allowed, stop=lambda: False, seconds=20, wait_limit=8):
        clock=Clock()
        return CooperativeGate(allowed, stop, seconds, wait_limit, 1, clock.now, clock.sleep), clock

    def test_same_inventory_resume(self):
        f=self.fixture()
        def inputs():
            calls=[0]
            def allowed():
                calls[0]+=1
                return not 10<=calls[0]<=12
            return allowed
        with self.assertRaises(Deferred):
            inventory(f.root, inputs(), f.pins)
        gate,clock=self.make_gate(inputs())
        got=verify_cooperatively(f.root, gate, f.pins)
        self.assertEqual(got, inventory(f.root, lambda: True, f.pins))
        self.assertEqual(gate.suspensions, 1)
        self.assertEqual(gate.wait_seconds, 3)

    def test_permanent_busy_bounded(self):
        gate,clock=self.make_gate(lambda: False, seconds=30, wait_limit=4)
        self.assertFalse(gate())
        self.assertEqual(clock.t,4)
        self.assertEqual(gate.wait_seconds,4)

    def test_deadline_and_explicit_stop(self):
        gate,clock=self.make_gate(lambda: False, seconds=3, wait_limit=8)
        self.assertFalse(gate())
        self.assertEqual(clock.t,3)
        gate,clock=self.make_gate(lambda: False, stop=lambda: True)
        self.assertFalse(gate())
        self.assertEqual(clock.t,0)

    def test_stop_during_wait(self):
        clock=Clock()
        gate=CooperativeGate(lambda: False, lambda: clock.t>=2,
                             20,8,1,clock.now,clock.sleep)
        self.assertFalse(gate())
        self.assertEqual(clock.t,2)

    def test_mutation_during_suspend_rejected(self):
        f=self.fixture()
        clock=Clock()
        count=[0]
        changed=[False]
        def allowed():
            count[0]+=1
            if count[0]==12:
                return False
            if clock.t and not changed[0]:
                changed[0]=True
                p=f.runtime/"ggml.dll"
                p.write_bytes(b"x"*p.stat().st_size)
            return True
        gate=CooperativeGate(allowed,lambda:False,20,8,1,clock.now,clock.sleep)
        with self.assertRaises(ValueError):
            verify_cooperatively(f.root,gate,f.pins)
        self.assertTrue(changed[0])

    def test_no_wait_if_clean(self):
        f=self.fixture()
        gate,clock=self.make_gate(lambda: True)
        self.assertEqual(verify_cooperatively(f.root,gate,f.pins),f.verify())
        self.assertEqual(gate.wait_seconds,0)

if __name__=="__main__":
    unittest.main()
