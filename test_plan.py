import unittest
import datetime as dt
from plan import make_plan
class PlanTests(unittest.TestCase):
    def sample(self,age=0,gate="eligible_for_review"):
        return {"observed_at":(dt.datetime.now(dt.timezone.utc)-dt.timedelta(minutes=age)).isoformat(),"host":{"gate":{"heavy_builds":gate}},"repositories":[{"repo":"owner/repo","archived":False,"checkouts":[]}],"streams":[{"name":"A","repo":"owner/repo"},{"name":"B","repo":None}],"warnings":[],"unmatched_checkouts":[]}
    def test_stale(self): self.assertEqual(make_plan(self.sample(16))["builds"],"blocked")
    def test_disk(self): self.assertEqual(make_plan(self.sample(gate="blocked"))["tasks"][0]["kind"],"host-review")
    def test_no_execution(self):
        p=make_plan(self.sample())
        self.assertEqual(p["mode"],"review_only")
        self.assertEqual(p["builds"],"review_required")
        self.assertEqual([x["kind"] for x in p["tasks"]],["repository-review","checkout-review"])

