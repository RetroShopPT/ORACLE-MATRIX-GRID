import unittest
from unittest.mock import patch
from resource_policy import parse_power,parse_idle,mobile_admission,local_policy,apply_mobile_gate,placement
class ResourcePolicyTests(unittest.TestCase):
    def node(self,role,**extra):
        return dict(id=role.replace("_","-"),role=role,platform={"windows_compute":"Windows","linux_compute":"Linux","pi_service":"Linux","mac_mobile":"Darwin"}[role],authorized=True,online=True,resource_ok=True,observed_at=1000,capabilities=["inference","training","coordination","apple","build","monitoring","cuda"],models=["qwen"],power="ac",idle_seconds=600,free_gib=35,**extra)
    def test_power_and_idle(self):
        self.assertEqual(parse_power("Now drawing from 'AC Power'"),"ac")
        self.assertEqual(parse_power("Now drawing from 'Battery Power'"),"battery")
        self.assertEqual(parse_power(""),"unknown")
        self.assertEqual(parse_idle('"HIDIdleTime" = 300000000000'),300)
        self.assertIsNone(parse_idle(""))
        for p,i in [("battery",600),("unknown",600),("ac",None),("ac",299),("ac",float("nan"))]:
            self.assertFalse(mobile_admission(p,i)["allowed"])
        self.assertTrue(mobile_admission("ac",300)["allowed"])
    def test_live_probe(self):
        with patch("resource_policy.platform.system",return_value="Darwin"),patch("resource_policy.read",side_effect=["Now drawing from 'Battery Power'",'"HIDIdleTime" = 900000000000']):
            self.assertFalse(local_policy()["allowed"])
    def test_never_relax(self):
        h={"gate":{"heavy_builds":"blocked","reasons":["swap"]},"compilation_gate":{"status":"eligible_for_review","max_jobs":1,"reasons":[]}}
        p={"background_mobile_guard_applicable":True,**mobile_admission("battery",600)}
        apply_mobile_gate(h,p)
        self.assertIn("swap",h["gate"]["reasons"]);self.assertEqual(h["compilation_gate"]["max_jobs"],0)
        apply_mobile_gate(h,{"background_mobile_guard_applicable":True,**mobile_admission("ac",600)})
        self.assertEqual(h["gate"]["heavy_builds"],"blocked")
    def test_windows_linux_first(self):
        nodes=[self.node(r) for r in ("mac_mobile","pi_service","linux_compute","windows_compute")]
        for job,expected in [("inference","windows-compute"),("training","windows-compute"),("coordination","pi-service"),("apple","mac-mobile")]:
            self.assertEqual(placement(job,nodes,now=1001)["selected"],expected)
        self.assertEqual(placement("inference",nodes,model="qwen",capability="cuda",now=1001)["selected"],"windows-compute")
    def test_unavailable_stale_unauthorized(self):
        n=self.node("windows_compute")
        for change in ({"online":False},{"authorized":False},{"resource_ok":False},{"observed_at":800},{"observed_at":1002},{"models":[]},{"capabilities":[]},{"platform":"Darwin"}):
            self.assertIsNone(placement("inference",[{**n,**change}],model="qwen",now=1001)["selected"])
    def test_mobile_and_pi_no_heavy_fallback(self):
        n=self.node("mac_mobile"); pi=self.node("pi_service")
        self.assertIsNone(placement("training",[n,pi],now=1001)["selected"])
        self.assertEqual(placement("training",[n,pi],allow_mobile_fallback=True,now=1001)["selected"],"mac-mobile")
        for change in ({"power":"battery"},{"idle_seconds":0},{"free_gib":24.9}):
            self.assertIsNone(placement("apple",[{**n,**change}],now=1001)["selected"])
    def test_duplicate_and_invalid(self):
        n=self.node("windows_compute")
        with self.assertRaises(ValueError):placement("training",[n,n],now=1001)
        with self.assertRaises(ValueError):placement("shell",[n],now=1001)
    def test_offline_fallback(self):
        w=self.node("windows_compute"); l=self.node("linux_compute")
        self.assertEqual(placement("inference",[{**w,"online":False},l],now=1001)["selected"],"linux-compute")
        self.assertFalse(placement("inference",[w],now=1001)["network_dispatch"])
    def test_model_install_reserve(self):
        from resource_policy import model_install_admission
        p={"background_mobile_guard_applicable":True,**mobile_admission("ac",600)}
        self.assertFalse(model_install_admission(35*1024**3,p)["allowed"])
        self.assertTrue(model_install_admission(51*1024**3,p)["allowed"])
    def test_scheduler_deferred_on_battery(self):
        import tempfile
        from pathlib import Path
        from scheduler import connect,enqueue,run_next
        with tempfile.TemporaryDirectory() as tmp:
            state=Path(tmp); db=connect(state/"scheduler.sqlite3"); enqueue(db,"self-test",automatic=True);db.close()
            with patch("scheduler.local_policy",return_value=mobile_admission("battery",600)),patch("scheduler.commands") as launch:
                self.assertEqual(run_next(auto=True,state=state)["status"],"deferred")
                launch.assert_not_called()
