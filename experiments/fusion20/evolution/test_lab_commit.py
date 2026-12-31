import os
import sqlite3
import unittest
from contextlib import closing
from multiprocessing import get_context

from lab_commit import commit, scratch_results


def interrupt(path):
    db = sqlite3.connect(path)
    db.execute("PRAGMA synchronous=FULL")
    if not commit(db, 0):
        os._exit(10)
    db.execute("INSERT INTO results VALUES (1,1)")
    os._exit(47)


class DeliveryTests(unittest.TestCase):
    modes = ("DELETE", "WAL")

    def test_sizes_and_visibility(self):
        for mode in self.modes:
            for n in range(8, 25):
                with self.subTest(mode=mode, n=n), scratch_results(mode) as (db, path):
                    self.assertEqual(db.execute("PRAGMA synchronous").fetchone(), (2,))
                    self.assertEqual(db.execute("PRAGMA journal_mode").fetchone(), (mode.lower(),))
                    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as reader:
                        for k in [1, 0, *range(2, n)]:
                            self.assertTrue(commit(db, k))
                            self.assertFalse(db.in_transaction)
                            self.assertEqual(reader.execute(
                                "SELECT value FROM results WHERE id=?", (k,)).fetchone(), (k*k,))
                        self.assertFalse(commit(db, 0))
                        self.assertEqual(reader.execute("SELECT COUNT(*) FROM results").fetchone(), (n,))
                self.assertFalse(path.parent.exists())

    def test_crash_before_ack(self):
        for m in self.modes:
            with self.subTest(mode=m), scratch_results(m) as (db, p):
                with closing(get_context("spawn").Process(target=interrupt, args=(p,))) as child:
                    child.start()
                    child.join(10)
                    if child.is_alive():
                        child.terminate()
                        child.join()
                        self.fail("child timeout")
                    self.assertEqual(child.exitcode, 47)
                self.assertEqual(db.execute("SELECT * FROM results").fetchall(), [(0, 0)])
                self.assertFalse(commit(db, 0))
                self.assertTrue(commit(db, 1))
                self.assertEqual(db.execute("PRAGMA integrity_check").fetchall(), [("ok",)])

    def test_failed_write(self):
        for m in self.modes:
            with scratch_results(m) as (db, _):
                db.execute("PRAGMA query_only=ON")
                with self.assertRaises(sqlite3.OperationalError):
                    commit(db, 1)
                self.assertFalse(db.in_transaction)
                self.assertEqual(db.execute("SELECT * FROM results").fetchall(), [])

    def test_conflict(self):
        with scratch_results("WAL") as (db, _):
            with db:
                db.execute("INSERT INTO results VALUES (2, 5)")
            with self.assertRaisesRegex(ValueError, "conflicting"):
                commit(db, 2)

    def test_out_of_scope(self):
        with self.assertRaises(ValueError), scratch_results("OFF"):
            self.fail()
        with scratch_results("WAL") as (db, _):
            for bad in (-1, 24, 1.0, False, "1"):
                with self.assertRaises(ValueError):
                    commit(db, bad)
            db.execute("BEGIN")
            with self.assertRaises(ValueError):
                commit(db, 1)
            self.assertTrue(db.in_transaction)
