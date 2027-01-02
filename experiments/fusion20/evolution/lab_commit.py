"""Private, disposable delivery lab. Never attach a live queue or archive."""
from contextlib import closing, contextmanager
from pathlib import Path
from sqlite3 import connect
from tempfile import TemporaryDirectory


@contextmanager
def scratch_results(mode):
    if mode not in ("DELETE", "WAL"):
        raise ValueError("unsupported journal")
    with TemporaryDirectory() as directory:
        path = Path(directory) / "results.db"
        with closing(connect(path)) as db:
            actual = db.execute("PRAGMA journal_mode=" + mode).fetchone()[0]
            db.execute("PRAGMA synchronous=FULL")
            if actual.upper() != mode or db.execute("PRAGMA synchronous").fetchone() != (2,):
                raise RuntimeError("storage mode unavailable")
            db.execute("CREATE TABLE results(id INTEGER PRIMARY KEY, value INTEGER)")
            yield db, path


def commit(db, key):
    """Only acknowledge a new row after this returns True. Never batch ACKs."""
    if type(key) is not int or not 0 <= key < 24:
        raise ValueError("invalid synthetic id")
    if db.in_transaction or db.isolation_level is None:
        raise ValueError("dedicated connection required")
    with db:
        inserted = db.execute("INSERT OR IGNORE INTO results VALUES (?,?)",
                              (key, key * key)).rowcount
        if not inserted:
            row = db.execute("SELECT value FROM results WHERE id=?", (key,)).fetchone()
            if row != (key * key,):
                raise ValueError("conflicting replay")
    return inserted == 1
