import contextlib
import unittest
from unittest.mock import patch
from lease_scope_timing import TimedScope


@contextlib.contextmanager
def normal():
    yield 42


class ScopeTests(unittest.TestCase):
    def test_components_and_result(self):
        s = TimedScope(normal())
        with patch("lease_scope_timing.perf_counter_ns", side_effect=[10, 12, 21, 25]):
            with s as x:
                self.assertEqual(x, 42)
                self.assertIsNone(s.result)
        self.assertEqual((s.result.enter_ns, s.result.body_ns,
                          s.result.exit_ns, s.result.scope_upper_ns), (2, 9, 4, 15))
        self.assertEqual(s.result.status, "exit_returned")

    def test_entry_exception_same_object(self):
        error = PermissionError("busy")
        @contextlib.contextmanager
        def fail():
            raise error
            yield
        s = TimedScope(fail())
        with self.assertRaises(PermissionError) as got:
            with s:
                self.fail("entered")
        self.assertIs(got.exception, error)
        self.assertEqual(s.result.status, "enter_error")
        self.assertIsNone(s.result.scope_upper_ns)
        self.assertIsNone(s.result.body_ns)

    def test_body_exception_same_object(self):
        error = ValueError("body")
        s = TimedScope(normal())
        with self.assertRaises(ValueError) as got:
            with s:
                raise error
        self.assertIs(got.exception, error)
        self.assertTrue(s.result.body_raised)
        self.assertEqual(s.result.status, "exit_returned")
        self.assertIsNotNone(s.result.scope_upper_ns)

    def test_exit_failure_not_release(self):
        error = OSError("release")
        @contextlib.contextmanager
        def fail():
            yield
            raise error
        s = TimedScope(fail())
        with self.assertRaises(OSError) as got:
            with s:
                pass
        self.assertIs(got.exception, error)
        self.assertEqual(s.result.status, "exit_error")
        self.assertIsNone(s.result.scope_upper_ns)

    def test_suppression_preserved(self):
        s = TimedScope(contextlib.suppress(ValueError))
        with s:
            raise ValueError()
        self.assertTrue(s.result.body_raised)
        self.assertTrue(s.result.suppressed)

    def test_opaque_suppression_evaluated_once(self):
        class Flag:
            count = 0
            def __bool__(self):
                self.count += 1
                return True
        flag = Flag()
        class CM:
            def __enter__(self):
                pass
            def __exit__(self, *exc):
                return flag
        s = TimedScope(CM())
        with s:
            raise ValueError()
        self.assertEqual(flag.count, 1)
        self.assertIsNone(s.result.suppressed)

    def test_reuse_rejected(self):
        s = TimedScope(normal())
        with s:
            pass
        with self.assertRaises(RuntimeError):
            with s:
                pass

    def test_exit_without_enter(self):
        with self.assertRaises(RuntimeError):
            TimedScope(normal()).__exit__(None, None, None)


if __name__ == "__main__":
    unittest.main()
