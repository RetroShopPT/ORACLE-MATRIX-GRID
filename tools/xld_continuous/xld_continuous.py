"""XLD continuous specialist pilot: local synthetic learning only, never production weights."""
import argparse, contextlib, ctypes, datetime as dt, json, math, os, platform, random, shutil, sqlite3, time
from pathlib import Path
DAY_LIMIT=4
MIN_INTERVAL=3600
MAX_EVENTS=512
TASKS=("carry", "borrow")
def utc():return dt.datetime.now(dt.timezone.utc)
def resources(root):
    system=platform.system()
    if system not in ("Windows","Linux"):return "dedicated Windows/Linux only"
    if shutil.disk_usage(root).free < (40 if system=="Windows" else 25)*1024**3:return "disk_headroom"
    try:
        if system=="Windows":
            class Memory(ctypes.Structure):
                _fields_=[("length",ctypes.c_ulong),("load",ctypes.c_ulong)]+[(k,ctypes.c_ulonglong) for k in ("total","available","page_total","page_free","virtual_total","virtual_free","extended")]
            m=Memory();m.length=ctypes.sizeof(m)
            if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):return "memory_unknown"
            if m.available<2*1024**3:return "low_memory"
            def times():
                vals=[ctypes.c_ulonglong() for _ in range(3)]
                if not ctypes.windll.kernel32.GetSystemTimes(*[ctypes.byref(x) for x in vals]):raise OSError()
                return [v.value for v in vals]
            a=times();time.sleep(.5);b=times()
            idle,kernel,user=[y-x for x,y in zip(a,b)]
            if kernel+user<=0 or 1-idle/(kernel+user)>.5:return "cpu_busy"
        else:
            mem=next(x for x in Path("/proc/meminfo").read_text().splitlines() if x.startswith("MemAvailable:"))
            if int(mem.split()[1])*1024<2*1024**3:return "low_memory"
            if os.getloadavg()[0]>(os.cpu_count() or 1)*.5:return "cpu_busy"
            if any("raspberry pi" in p.read_bytes()[:256].decode(errors="ignore").lower() for p in (Path("/proc/device-tree/model"),) if p.is_file()):return "pi_service_only"
    except (OSError,ValueError,StopIteration,AttributeError):return "resource_unknown"
    return None
def connect(root):
    f=root/"continuous-learning.sqlite3"
    if f.is_symlink():raise ValueError("state symlink")
    c=sqlite3.connect(f,timeout=2);c.row_factory=sqlite3.Row
    c.executescript("""CREATE TABLE IF NOT EXISTS settings(id INTEGER PRIMARY KEY CHECK(id=1),mode TEXT NOT NULL, failures INTEGER NOT NULL, last_attempt REAL NOT NULL, attempts INTEGER NOT NULL, day TEXT NOT NULL, daily INTEGER NOT NULL, last_status TEXT NOT NULL);
      INSERT OR IGNORE INTO settings VALUES(1,'paused',0,0,0,'',0,'initialized');
      CREATE TABLE IF NOT EXISTS models(task TEXT PRIMARY KEY, weights TEXT NOT NULL, revision INTEGER NOT NULL);
      CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, observed TEXT NOT NULL, task TEXT NOT NULL, status TEXT NOT NULL, metrics TEXT NOT NULL);
    """)
    return c
def samples(task,attempt):
    # All 65536 operand pairs partitioned disjointly by a fixed bijection.
    # Training shards change by cycle; validation and audit partitions never train.
    rng=random.Random(31071+attempt*173)
    train=rng.sample(range(0,49152),4096)
    valid=random.Random(89915).sample(range(49152,57344),1024)
    audit=rng.sample(range(57344,65536),1024)
    def rows(ids):
        for i in ids:
            v=(i*40503+7919)%65536;a,b=v//256,v%256
            yield (a/255,b/255,1.0), int(a+b>255 if task=="carry" else a<b)
    return list(rows(train)),list(rows(valid)),list(rows(audit))
def score(w,rows):
    return sum(int((sum(x*y for x,y in zip(w,f))>=0)==bool(t)) for f,t in rows)
def train(task,attempt,w):
    tr,va,te=samples(task,attempt);candidate=list(w)
    start=time.monotonic()
    for _ in range(8):
        for f,t in tr:
            z=max(-30,min(30,sum(a*b for a,b in zip(candidate,f))))
            err=t-1/(1+math.exp(-z))
            for j in range(3):candidate[j]+=.06*err*f[j]
    b,v=score(w,va),score(candidate,va);bt,vt=score(w,te),score(candidate,te)
    # Strict improvement on validation, no regression on independent audit shard.
    # Only the isolated specialist checkpoint may advance, never LLM weights.
    accept=v>b and vt>=bt
    return candidate,dict(validation_before=b,validation_after=v,audit_before=bt,audit_after=vt,total=len(te),training_samples=len(tr),elapsed_ms=round((time.monotonic()-start)*1000),accepted_experimental=accept,production_promoted=False)
@contextlib.contextmanager
def singleton(root,shared_lock=None):
    path=shared_lock or root/"worker.lock"
    if path.is_symlink():raise ValueError("lock symlink")
    with path.open("a+b") as f:
        f.seek(0,2)
        if f.tell()==0:f.write(b"0");f.flush()
        f.seek(0)
        if os.name=="nt":
            import msvcrt
            msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        try:yield
        finally:
            f.seek(0)
            if os.name=="nt":msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
            else:fcntl.flock(f,fcntl.LOCK_UN)
def tick(root,check=resources,now=None,trainer=train,shared_lock=None):
    now=now or utc();day=now.date().isoformat()
    try:
        with singleton(root,shared_lock),contextlib.closing(connect(root)) as c:
            s=c.execute("SELECT * FROM settings").fetchone()
            if s["mode"]!="running":return {"status":s["mode"]}
            if s["last_status"]=="running":
                with c:c.execute("UPDATE settings SET mode='paused',last_status='interrupted_review' WHERE id=1")
                return {"status":"interrupted_review"}
            if s["day"]==day and s["daily"]>=DAY_LIMIT or now.timestamp()-s["last_attempt"]<MIN_INTERVAL:return {"status":"cooldown"}
            reason=check(root)
            if reason:
                with c:c.execute("UPDATE settings SET last_status=? WHERE id=1",("deferred:"+reason,))
                return {"status":"deferred","reason":reason}
            attempt=s["attempts"]+1;task=TASKS[(attempt-1)%len(TASKS)]
            old=c.execute("SELECT * FROM models WHERE task=?",(task,)).fetchone()
            w=json.loads(old["weights"]) if old else [0.0,0.0,0.0]
            if len(w)!=3 or any(type(x) not in (int,float) or not math.isfinite(x) or abs(x)>1000 for x in w):raise ValueError("invalid checkpoint")
            with c:c.execute("UPDATE settings SET last_attempt=?,attempts=?,day=?,daily=?,last_status='running' WHERE id=1",(now.timestamp(),attempt,day,s["daily"]+1 if s["day"]==day else 1))
            try:
                candidate,report=trainer(task,attempt,w)
                if len(candidate)!=3 or any(not math.isfinite(x) or abs(x)>1000 for x in candidate):raise ValueError("invalid candidate")
                if report["production_promoted"] is not False:raise ValueError("promotion prohibited")
                if check(root):raise RuntimeError("resource gate changed")
                status="experimental_checkpoint_accepted" if report["accepted_experimental"] else "no_improvement"
                with c:
                    if report["accepted_experimental"]:
                        c.execute("INSERT OR REPLACE INTO models VALUES(?,?,?)",(task,json.dumps(candidate),old["revision"]+1 if old else 1))
                    c.execute("INSERT INTO events(observed,task,status,metrics) VALUES(?,?,?,?)",(now.isoformat(),task,status,json.dumps(report)))
                    c.execute("UPDATE settings SET failures=0,last_status=? WHERE id=1",(status,))
                    c.execute("DELETE FROM events WHERE id NOT IN (SELECT id FROM events ORDER BY id DESC LIMIT ?)",(MAX_EVENTS,))
                return dict(status=status,task=task,**report)
            except Exception:
                with c:
                    c.execute("UPDATE settings SET failures=failures+1,last_status='failed',mode=CASE WHEN failures+1>=3 THEN 'paused' ELSE mode END WHERE id=1")
                return {"status":"failed"}
    except (OSError,sqlite3.OperationalError):return {"status":"busy_or_unavailable"}
def status(root):
    with contextlib.closing(connect(root)) as c:
        return dict(settings=dict(c.execute("SELECT * FROM settings").fetchone()),checkpoints=[dict(r) for r in c.execute("SELECT task,revision FROM models")],recent=[dict(r) for r in c.execute("SELECT observed,task,status,metrics FROM events ORDER BY id DESC LIMIT 10")])
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("command",choices=["resume","pause","tick","status"]);p.add_argument("--root",type=Path,required=True);p.add_argument("--shared-lock",type=Path);a=p.parse_args()
    if platform.system() not in ("Windows","Linux"):p.error("dedicated Windows/Linux only")
    if os.name=="nt" and a.root.resolve().drive.upper()!="E:":p.error("Windows storage must be E:")
    a.root.mkdir(parents=True,exist_ok=True)
    if a.command=="tick":r=tick(a.root,shared_lock=a.shared_lock)
    elif a.command=="status":r=status(a.root)
    else:
        with singleton(a.root,a.shared_lock),contextlib.closing(connect(a.root)) as c:
            with c:c.execute("UPDATE settings SET mode=?,failures=0,last_status='manual_control' WHERE id=1",("running" if a.command=="resume" else "paused",))
        r=status(a.root)
    print(json.dumps(r,sort_keys=True));return 1 if r.get("status")=="failed" else 0
if __name__=="__main__":raise SystemExit(main())
