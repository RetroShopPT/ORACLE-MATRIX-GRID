import tempfile,unittest
from pathlib import Path
from learning_engine import connect,capture,summary
class ContinuousLearningTests(unittest.TestCase):
    def test_idempotent(self):
        with tempfile.TemporaryDirectory() as d:
            db=connect(Path(d)/"learn.db")
            status={"observed_at":"2026-12-16T22:00:00+00:00","host":{"free_gib":25,"load_1m":2,"swap_used_mib":1024,"gate":{"heavy_builds":"blocked"}}}
            job={"id":1,"kind":"self-test","status":"succeeded","started":"2026-12-16T22:00:00+00:00","finished":"2026-12-16T22:00:01+00:00"}
            capture(db,status,[job]); capture(db,status,[job]); s=summary(db)
            self.assertEqual(s["host_observations"],1); self.assertEqual(s["job_outcomes"][0]["observations"],1); self.assertEqual(s["job_outcomes"][0]["mean_elapsed_ms"],1000); self.assertIsNone(s["observed_free_gib_change"]); db.close()

