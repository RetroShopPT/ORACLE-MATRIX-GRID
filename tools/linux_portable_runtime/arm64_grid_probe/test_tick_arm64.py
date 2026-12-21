from pathlib import Path
import tempfile
import matrix_grid_m2 as m
from grid_periodic import tick
now=1797861000
with tempfile.TemporaryDirectory() as d:
    c=m.connect(Path(d)/"q.db")
    c.executemany("INSERT INTO heartbeats VALUES (?,?,?)",[("windows-01",now,1),("linux-01",now,1)]);c.commit()
    assert tick(c,{"windows-01","linux-01"},enabled=False,now=now)["status"]=="disabled"
    a=tick(c,{"windows-01","linux-01"},enabled=True,now=now)
    rows=[r for r in a["jobs"] if r["kind"]=="arm64_block47_probe"]
    assert len(rows)==1 and rows[0]["node"]=="linux-01" and rows[0]["status"]=="queued"
    a=tick(c,{"windows-01","linux-01"},enabled=True,now=now+1)
    assert [r for r in a["jobs"] if r["kind"]=="arm64_block47_probe"][0]["status"]=="existing"
    c.execute("UPDATE jobs SET state='digest_verified' WHERE kind='arm64_block47_probe'");c.commit()
    a=tick(c,{"windows-01","linux-01"},enabled=True,now=now+2)
    assert [r for r in a["jobs"] if r["kind"]=="arm64_block47_probe"][0]["status"]=="existing"
    assert c.execute("SELECT COUNT(*) FROM jobs WHERE kind='arm64_block47_probe'").fetchone()[0]==1
    assert len([r for r in tick(c,{"windows-01"},enabled=True,now=now+3)["jobs"] if r["kind"]=="arm64_block47_probe"])==0
    c.close()
print("PASS: existing periodic tick, daily deduplication, enabled-only and enrolled Linux")
