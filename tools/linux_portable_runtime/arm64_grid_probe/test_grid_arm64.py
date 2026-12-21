import tempfile, time
from pathlib import Path
import matrix_grid_m2 as m
KEY=b"x"*32
N=1797861000
with tempfile.TemporaryDirectory() as d:
    c=m.connect(Path(d)/"q.db")
    c.execute("INSERT INTO heartbeats VALUES (?,?,?)",("windows-01",N,1));c.commit()
    assert m.enqueue_auto(c,"1"*32,"arm64_block47_probe",{"windows-01","linux-01"},N)["status"]=="deferred"
    c.execute("INSERT INTO heartbeats VALUES (?,?,?)",("linux-01",N,1));c.commit()
    assert m.enqueue_auto(c,"1"*32,"arm64_block47_probe",{"windows-01","linux-01"},N)["node"]=="linux-01"
    assert m.enqueue_auto(c,"1"*32,"arm64_block47_probe",{"linux-01"},N)["status"]=="existing"
    assert m.enqueue_auto(c,"2"*32,"arm64_block47_probe",{"linux-01"},N,one_pending_kind=True)["status"]=="pending_kind"
    try:m.enqueue(c,"windows-01","arm64_block47_probe",N)
    except m.Rejected:pass
    else:raise AssertionError("Windows assignment")
    job=m.process(c,m.packet(KEY,"linux-01","claim",{},N),{"linux-01":KEY},N)["job"]
    def finish(digest):return m.process(c,m.packet(KEY,"linux-01","finish",{"id":job["id"],"result":{"status":"ok","digest":digest,"elapsed_ms":500}},N),{"linux-01":KEY},N)
    try:finish("0"*64)
    except m.Rejected:pass
    else:raise AssertionError("wrong digest accepted")
    assert finish(m.ARM64_DIGEST)["state"]=="digest_verified"
    assert finish(m.ARM64_DIGEST)["state"]=="digest_verified"
    assert c.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]==1
    assert m.run_probe("hash_probe",Path(d),gate=lambda _:True)["status"]=="ok"
    assert m.run_probe("arm64_block47_probe",Path(d),gate=lambda _:False)["status"]=="blocked"
    c.close()
print("PASS: linux-only placement, stale/unready exclusion, dedupe, lease, bad digest rejection, completion idempotence, legacy hash and resource gate")
