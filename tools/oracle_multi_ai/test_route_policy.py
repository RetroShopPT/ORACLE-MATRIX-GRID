import unittest
import route_policy as r
class Tests(unittest.TestCase):
    def test_local_first(self):
        self.assertEqual(r.plan("coding",local_state="ready",configured={"meta":True})["choice"],"oracle_local")
    def test_default_no_spend(self):
        self.assertIsNone(r.plan("coding",local_state="deferred",configured={"meta":True})["choice"])
    def test_limits_zero(self):
        self.assertIsNone(r.plan("coding",local_state="deferred",configured={"meta":True},approved_cloud=True,reviewed_public=True)["choice"])
    def test_rotates_to_least_used(self):
        p=r.plan("coding",local_state="deferred",configured={"meta":True,"claude":True},approved_cloud=True,reviewed_public=True,daily_call_limits={"meta":5,"claude":5},daily_calls={"meta":4,"claude":1})
        self.assertEqual(p["choice"],"claude");self.assertFalse(p["executed"])
    def test_privacy_gate(self):
        p=r.plan("coding",local_state="deferred",configured={"meta":True},approved_cloud=True,reviewed_public=False,daily_call_limits={"meta":5})
        self.assertIsNone(p["choice"])
    def test_exhausted(self):
        p=r.plan("coding",local_state="deferred",configured={"meta":True},approved_cloud=True,reviewed_public=True,daily_call_limits={"meta":1},daily_calls={"meta":1})
        self.assertIsNone(p["choice"])
if __name__=="__main__":unittest.main()
