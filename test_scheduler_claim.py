"""Isolated scheduler claim/cancel race: real SQLite, local synthetic child."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import scheduler


def exercise(cancel):
    """Force an operator cancellation between planning and claiming a job.

    A real second SQLite connection uses the scheduler's public cancel path.
    Only the planned command is substituted with a deterministic marker write.
    """
    with tempfile.TemporaryDirectory() as folder:
        state = Path(folder)
        marker = state / "synthetic-marker"
        db_path = state / "scheduler.sqlite3"
        db = scheduler.connect(db_path)
        try:
            job_id = scheduler.enqueue(db, "self-test")
        finally:
            db.close()

        def planned(job, current_state):
            assert current_state == state and job["id"] == job_id
            if cancel:
                with patch.object(scheduler, "STATE", state), contextlib.redirect_stdout(io.StringIO()) as out:
                    scheduler.main(["cancel", str(job_id)])
                assert json.loads(out.getvalue()) == {"cancelled": job_id}
            return state, [[sys.executable, "-c",
                            "from pathlib import Path; Path('synthetic-marker').write_text('executed')"]], 5

        with patch.object(scheduler, "commands", side_effect=planned), patch.object(
            scheduler, "bounded_run", wraps=scheduler.bounded_run
        ) as launched:
            result = scheduler.run_next(state=state)
            calls = launched.call_count
        db = scheduler.connect(db_path)
        try:
            row = dict(db.execute("SELECT status,started,finished,note FROM jobs WHERE id=?", (job_id,)).fetchone())
        finally:
            db.close()
        return dict(result=result, row=row, launched=calls, marker=marker.exists(),
                    log=(state / f"job-{job_id}-1.log").exists())


class ClaimTests(unittest.TestCase):
    def test_operator_cancel_wins_before_claim(self):
        e = exercise(True)
        self.assertEqual(e["result"]["status"], "deferred")
        self.assertEqual(e["row"]["status"], "cancelled")
        self.assertIsNone(e["row"]["started"])
        self.assertIsNotNone(e["row"]["finished"])
        self.assertIsNone(e["row"]["note"])
        self.assertEqual(e["launched"], 0)
        self.assertFalse(e["marker"])
        self.assertFalse(e["log"])

    def test_uncancelled_job_still_executes_once(self):
        e = exercise(False)
        self.assertEqual(e["result"]["status"], "succeeded")
        self.assertEqual(e["row"]["status"], "succeeded")
        self.assertIsNotNone(e["row"]["started"])
        self.assertIsNotNone(e["row"]["finished"])
        self.assertEqual(e["launched"], 1)
        self.assertTrue(e["marker"])
        self.assertTrue(e["log"])

    def test_cancellation_after_claim_still_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            state = Path(folder)
            db = scheduler.connect(state / "scheduler.sqlite3")
            try:
                jid = scheduler.enqueue(db, "self-test")
                with db:
                    db.execute("UPDATE jobs SET status='running' WHERE id=?", (jid,))
            finally:
                db.close()
            with patch.object(scheduler, "STATE", state):
                with self.assertRaisesRegex(ValueError, "Only queued"):
                    scheduler.main(["cancel", str(jid)])
            db = scheduler.connect(state / "scheduler.sqlite3")
            try:
                self.assertEqual(db.execute("SELECT status FROM jobs WHERE id=?", (jid,)).fetchone()[0], "running")
            finally:
                db.close()


if __name__ == "__main__":
    unittest.main()
