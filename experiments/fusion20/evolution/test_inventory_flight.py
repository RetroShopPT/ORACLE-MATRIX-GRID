import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from time import monotonic, sleep
from unittest.mock import Mock

from inventory_flight import InventoryReader, Unavailable, read_direct


def payload(n):
    return {"models": [{"name": "a", "size": n}]}


class InventoryTests(unittest.TestCase):
    def group(self, first):
        entered, release = Event(), Event()

        def blocked():
            entered.set()
            if not release.wait(5):
                raise TimeoutError
            return first()

        fetch = Mock()
        fetch.side_effect = lambda: blocked() if fetch.call_count == 1 else payload(9)
        reader = InventoryReader(fetch, wait_seconds=4, max_waiters=7)
        with ThreadPoolExecutor(max_workers=8) as pool:
            jobs = [pool.submit(reader.read)]
            try:
                self.assertTrue(entered.wait(2))
                jobs.extend(pool.submit(reader.read) for _ in range(7))
                limit = monotonic() + 2
                while monotonic() < limit:
                    with reader._lock:
                        if reader._active.waiters == 7:
                            break
                    sleep(.001)
                else:
                    self.fail("callers failed to overlap")
                with self.assertRaisesRegex(Unavailable, "busy"):
                    reader.read()
                other = InventoryReader(lambda: payload(6), wait_seconds=1)
                self.assertEqual(other.read(), (("a", 6),))
            finally:
                release.set()
        self.assertEqual(fetch.call_count, 1)
        self.assertEqual(reader.read(), (("a", 9),))
        self.assertEqual(fetch.call_count, 2)
        return jobs

    def test_burst_scope_capacity_and_freshness(self):
        for job in self.group(lambda: payload(1)):
            self.assertEqual(job.result(), (("a", 1),))

    def test_empty_is_not_failure(self):
        for job in self.group(lambda: {"models": []}):
            self.assertEqual(job.result(), ())

    def test_failure_wakes_all_and_recovers(self):
        jobs = self.group(Mock(side_effect=TimeoutError("private detail")))
        self.assertEqual(len({id(j.exception()) for j in jobs}), 8)
        for job in jobs:
            exc = job.exception()
            self.assertIsInstance(exc, Unavailable)
            self.assertNotIn("private detail", str(exc))
            self.assertIsNone(exc.__context__)

    def test_interrupted_owner_releases_waiters(self):
        jobs = self.group(Mock(side_effect=KeyboardInterrupt))
        self.assertIsInstance(jobs[0].exception(), KeyboardInterrupt)
        for job in jobs[1:]:
            self.assertIsInstance(job.exception(), Unavailable)

    def test_timeout_does_not_replace_owner(self):
        entered, release = Event(), Event()

        def blocked():
            entered.set()
            if not release.wait(3):
                raise TimeoutError
            return payload(1)

        fetch = Mock(side_effect=blocked)
        reader = InventoryReader(fetch, wait_seconds=.01, max_waiters=1)
        with ThreadPoolExecutor(max_workers=1) as pool:
            job = pool.submit(reader.read)
            try:
                self.assertTrue(entered.wait(1))
                for _ in range(2):
                    with self.assertRaisesRegex(Unavailable, "expired"):
                        reader.read()
                self.assertEqual(fetch.call_count, 1)
            finally:
                release.set()
        self.assertEqual(job.result(), (("a", 1),))

    def test_reentrant_read(self):
        def fetch():
            with self.assertRaisesRegex(Unavailable, "busy"):
                reader.read()
            return payload(4)
        reader = InventoryReader(fetch, wait_seconds=1)
        self.assertEqual(reader.read(), (("a", 4),))

    def test_snapshot_is_detached_and_sorted(self):
        source = payload(2)
        source["models"].insert(0, {"name": "b", "size": 0, "details": {}})
        reader = InventoryReader(lambda: source, wait_seconds=1)
        result = reader.read()
        source["models"].clear()
        self.assertEqual(result, (("a", 2), ("b", 0)))
        self.assertEqual(reader.read(), ())

    def test_reject_invalid_result_in_both_paths(self):
        for obj in [None, {}, {"models": {}}, {"models": [None]},
                    {"models": payload(1)["models"] * 2},
                    {"models": [{"name": " ", "size": 1}]},
                    payload(-1), payload(True), payload(1.0), payload("1")]:
            supplier = lambda: obj
            with self.assertRaises(Unavailable):
                read_direct(supplier)
            with self.assertRaises(Unavailable):
                InventoryReader(supplier, wait_seconds=1).read()

    def test_limits(self):
        for seconds, cap in [(0, 1), (float("nan"), 1), (float("inf"), 1),
                             (True, 1), (1, 0), (1, False), (1, 1.5)]:
            with self.assertRaises(ValueError):
                InventoryReader(dict, wait_seconds=seconds, max_waiters=cap)
