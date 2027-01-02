"""Exercise an interrupted archive transaction only on disposable SQLite data."""
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from multiprocessing import get_context

from stage_trace import StageTrace


def interrupt(directory):
    db = sqlite3.connect(Path(directory) / "fixture.sqlite3")
    db.execute("PRAGMA cache_size=3")
    db.execute("PRAGMA synchronous=FULL")
    db.execute("BEGIN IMMEDIATE")
    db.execute("UPDATE jobs SET flag=1")
    # Simulate the worker disappearing after spilling dirty pages, before commit.
    os._exit(47)


class ArchiveTests(unittest.TestCase):
    def test_interrupted_commit(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / "fixture.sqlite3"
            with closing(sqlite3.connect(p)) as db:
                db.execute("PRAGMA journal_mode=DELETE")
                db.execute("CREATE TABLE jobs(flag INTEGER, payload BLOB)")
                db.executemany("INSERT INTO jobs VALUES (0,zeroblob(3600))",
                               [()] * 48)
                db.commit()

            process = get_context("spawn").Process(target=interrupt, args=(directory,))
            with closing(process) as child:
                child.start()
                child.join(15)
                if child.is_alive():
                    child.terminate()
                    child.join()
                    self.fail("fixture timeout")
                self.assertEqual(child.exitcode, 47)
            trace = StageTrace()
            trace.enter("verify")
            with closing(sqlite3.connect(p.as_uri() + "?mode=ro", uri=True)) as db:
                with self.assertRaises(sqlite3.OperationalError) as caught:
                    db.execute("SELECT COUNT(*) FROM jobs").fetchone()
            self.assertEqual(caught.exception.sqlite_errorcode, 776)
            self.assertEqual(trace.snapshot()["stage"], "verify")
            # Only the temporary fixture is opened in writable mode.
            with closing(sqlite3.connect(p)) as db:
                self.assertEqual(db.execute("PRAGMA integrity_check").fetchall(), [("ok",)])
                self.assertEqual(db.execute("SELECT COUNT(*), SUM(flag) FROM jobs").fetchone(),
                                 (48, 0))
            with closing(sqlite3.connect(p.as_uri() + "?mode=ro", uri=True)) as db:
                self.assertEqual(db.execute("SELECT COUNT(*) FROM jobs").fetchone(), (48,))
