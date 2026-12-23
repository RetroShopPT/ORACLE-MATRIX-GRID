"""No private files, networking, scheduler, model or external dependencies."""
from contextlib import closing
import gzip
import io
from pathlib import Path
import sqlite3
import tarfile
import tempfile
import time
import unittest
from restore_witness import LIMIT, rehearse, sha, verified_archive

def tar_bytes(entries):
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w", format=tarfile.PAX_FORMAT) as tf:
        for name, data, kind in entries:
            member = tarfile.TarInfo(name)
            member.type = kind
            if kind in (tarfile.REGTYPE, tarfile.AREGTYPE):
                member.size = len(data)
                tf.addfile(member, io.BytesIO(data))
            else:
                member.linkname = "notes.txt" if kind in (tarfile.SYMTYPE, tarfile.LNKTYPE) else ""
                tf.addfile(member)
    return gzip.compress(stream.getvalue(), mtime=0)

def regular(name, data):
    return name, data, tarfile.REGTYPE

class RestoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.scratch = self.root/"scratch"
        self.scratch.mkdir()
        self.path = self.root/"archive.tar.gz"
        self.content = {"notes.txt":b"verified synthetic notes", "state/count.txt":b"7"}
        self.manifest = {k:(len(v),sha(v)) for k,v in self.content.items()}
        self.entries = [regular(k,v) for k,v in self.content.items()]

    def write(self, entries):
        self.path.write_bytes(tar_bytes(entries))
        return sha(self.path.read_bytes())

    def negatives(self):
        good = self.entries
        return {
            "missing":good[:1],
            "altered_equal_size":[regular("notes.txt",b"x"*len(self.content["notes.txt"])),good[1]],
            "extra":good+[regular("extra.txt",b"extra")],
            "duplicate":good+[good[0]],
            "traversal":good+[regular("../outside.txt",b"no")],
            "absolute":good+[regular("/outside.txt",b"no")],
            "backslash":good+[regular("state\\count.txt",b"7")],
            "case_alias":good+[regular("NOTES.TXT",self.content["notes.txt"])],
            "device":good+[("NUL.txt",b"",tarfile.REGTYPE)],
            "symlink":good+[("link",b"",tarfile.SYMTYPE)],
            "hardlink":good+[("link",b"",tarfile.LNKTYPE)],
            "fifo":good+[("pipe",b"",tarfile.FIFOTYPE)],
            "file_parent":good+[regular("state",b"not a directory")],
            "wrong_size":[regular("notes.txt",b"short"),good[1]],
        }

    def test_reference_and_candidate_negative_controls(self):
        baseline = rejected = 0
        for label, entries in self.negatives().items():
            with self.subTest(case=label):
                pin = self.write(entries)
                # Same archive bytes and outer digest, independent expected file inventory.
                verified_archive(self.path,pin)
                baseline += 1
                with self.assertRaises((ValueError,tarfile.TarError)):
                    with rehearse(self.path,pin,self.manifest,scratch_parent=self.scratch):
                        self.fail("invalid archive yielded a restored tree")
                rejected += 1
                self.assertEqual(list(self.scratch.iterdir()),[])
                self.assertFalse((self.root/"outside.txt").exists())
        print(f"NEGATIVE controls: hash-only accepts {baseline}; rehearsal rejects {rejected}")

    def test_valid_and_interruption(self):
        pin = self.write([("state",b"",tarfile.DIRTYPE),*self.entries])
        with rehearse(self.path,pin,self.manifest,scratch_parent=self.scratch) as root:
            self.assertEqual({str(p.relative_to(root)).replace("\\","/"):p.read_bytes()
                              for p in root.rglob("*") if p.is_file()},self.content)
        self.assertEqual(list(self.scratch.iterdir()),[])
        with self.assertRaisesRegex(RuntimeError,"simulated interruption"):
            with rehearse(self.path,pin,self.manifest,scratch_parent=self.scratch):
                raise RuntimeError("simulated interruption")
        self.assertEqual(list(self.scratch.iterdir()),[])

    def test_wrong_archive_hash(self):
        self.write(self.entries)
        with self.assertRaises(ValueError):
            with rehearse(self.path,"0"*64,self.manifest,scratch_parent=self.scratch):
                self.fail("bad compressed digest")

    def test_manifest_alias_and_parent_collision(self):
        pin = self.write(self.entries)
        for bad in (dict(self.manifest,**{"NOTES.TXT":self.manifest["notes.txt"]}),
                    dict(self.manifest,**{"state":(0,sha(b""))}),
                    dict(self.manifest,**{"STATE/extra.txt":(0,sha(b""))})):
            with self.assertRaises(ValueError):
                with rehearse(self.path,pin,bad,scratch_parent=self.scratch):
                    self.fail("bad manifest")

    def test_expansion_bound(self):
        self.path.write_bytes(gzip.compress(b"\0"*(LIMIT+1)))
        with self.assertRaises(ValueError):
            with rehearse(self.path,sha(self.path.read_bytes()),self.manifest,
                          scratch_parent=self.scratch):
                self.fail("oversized expansion")

    def test_sqlite_snapshot_recovery(self):
        live = self.root/"live.sqlite"
        snapshot = self.root/"snapshot.sqlite"
        with closing(sqlite3.connect(live)) as src:
            src.execute("PRAGMA journal_mode=WAL")
            src.execute("PRAGMA wal_autocheckpoint=0")
            src.execute("CREATE TABLE work (job INTEGER PRIMARY KEY, completed INTEGER)")
            src.executemany("INSERT INTO work VALUES (?,?)",[(1,1),(2,0),(3,1)])
            src.commit()
            self.assertGreater((self.root/"live.sqlite-wal").stat().st_size,0)
            # Hashing the main file alone does not capture committed WAL changes.
            raw = self.root/"raw-main-only.sqlite"
            raw.write_bytes(live.read_bytes())
            with closing(sqlite3.connect(raw)) as db:
                try:
                    raw_rows = db.execute("SELECT job,completed FROM work ORDER BY job").fetchall()
                except sqlite3.DatabaseError:
                    raw_rows = None
                self.assertNotEqual(raw_rows, [(1,1),(2,0),(3,1)])
            with closing(sqlite3.connect(snapshot)) as dst:
                src.backup(dst)
                dst.execute("PRAGMA journal_mode=DELETE")
            # Verify committed snapshot, not mutable source state after backup.
            src.execute("UPDATE work SET completed=1 WHERE job=2")
            src.commit()
            content = snapshot.read_bytes()
            pin = self.write([regular("checkpoint.sqlite",content)])
            manifest = {"checkpoint.sqlite":(len(content),sha(content))}
            with rehearse(self.path,pin,manifest,scratch_parent=self.scratch) as root:
                with closing(sqlite3.connect((root/"checkpoint.sqlite").as_uri()+"?mode=ro",uri=True)) as db:
                    self.assertEqual(db.execute("PRAGMA integrity_check").fetchall(),[("ok",)])
                    self.assertEqual(db.execute("SELECT job,completed FROM work ORDER BY job").fetchall(),
                                     [(1,1),(2,0),(3,1)])
                    self.assertEqual(db.execute("SELECT job FROM work WHERE completed=0").fetchall(),[(2,)])
                # Isolated resume: pending job executed once, idempotent on second attempt.
                with closing(sqlite3.connect(root/"checkpoint.sqlite")) as db:
                    with db:
                        first=db.execute("UPDATE work SET completed=1 WHERE job=2 AND completed=0").rowcount
                    with db:
                        second=db.execute("UPDATE work SET completed=1 WHERE job=2 AND completed=0").rowcount
                    self.assertEqual((first,second),(1,0))
                    print("SQLITE: raw main-only snapshot fails; consistent snapshot restores 3/3 rows; resume updates 1 then 0")
            self.assertEqual(list(self.scratch.iterdir()),[])

if __name__ == "__main__":
    unittest.main()
