"""Experimental, process-local inventory reads. No network or routing here."""
from threading import TIMEOUT_MAX, Event, Lock, get_ident


class Unavailable(OSError):
    """No usable inventory. Never infer readiness from this result."""


def read_direct(fetch):
    """Fetch once. The trusted, fixed-scope supplier must enforce its own deadline."""
    try:
        rows = fetch()["models"]
        if not isinstance(rows, list):
            raise ValueError
        sizes = {}
        for row in rows:
            name, size = row["name"], row["size"]
            if (type(name) is not str or not name.strip() or name in sizes
                    or type(size) is not int or size < 0):
                raise ValueError
            sizes[name] = size
        return tuple(sorted(sizes.items()))
    except Exception:
        pass
    raise Unavailable("invalid or unavailable inventory")


class _Flight:
    def __init__(self):
        self.owner = get_ident()
        self.waiters = 0
        self.done = Event()
        self.result = None


class InventoryReader:
    """One instance per fixed engine, identity and visibility scope.

    Share only overlapping metadata reads. The timeout bounds waiting for
    another caller, not the supplier's I/O. There is no completed-result cache.
    """

    def __init__(self, fetch, *, wait_seconds, max_waiters=16):
        if (type(wait_seconds) not in (int, float)
                or not 0 < wait_seconds <= TIMEOUT_MAX
                or type(max_waiters) is not int or max_waiters < 1
                or not callable(fetch)):
            raise ValueError("invalid inventory supplier or limits")
        self._fetch = fetch
        self._timeout = wait_seconds
        self._limit = max_waiters
        self._lock = Lock()
        self._active = None

    def read(self):
        with self._lock:
            flight = self._active
            leader = flight is None
            if leader:
                self._active = flight = _Flight()
            elif flight.owner == get_ident() or flight.waiters >= self._limit:
                raise Unavailable("inventory busy")
            else:
                flight.waiters += 1

        if leader:
            try:
                flight.result = read_direct(self._fetch)
            finally:
                with self._lock:
                    self._active = None
                    flight.done.set()
        else:
            try:
                if not flight.done.wait(self._timeout):
                    raise Unavailable("inventory wait expired")
            finally:
                with self._lock:
                    flight.waiters -= 1
        if flight.result is None:
            raise Unavailable("inventory unavailable")
        return flight.result
