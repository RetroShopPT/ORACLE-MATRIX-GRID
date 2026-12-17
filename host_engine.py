#!/usr/bin/env python3
"""ORACLE Host Intelligence: bounded local work, compact output, measured recipe history."""
import argparse, datetime as dt, hashlib, json, os, re, shutil, sqlite3, stat, subprocess, time, fcntl
from collections import Counter
from pathlib import Path
from orchestrator import ROOT, atomic
from monitor import snapshot

STATE=ROOT/"state"; LIMIT=32*1024**2
TOOLS=("python3","git","gh","swift","xcodebuild","cmake","ninja","clang","rg","jq","ffmpeg","magick","ccache","sccache","verilator","quartus_sh")
RECIPES=("git-summary","source-summary","log-summary","json-summary","file-hash")
SKIP={".git","node_modules","build","DerivedData","vendor","__pycache__",".build","dist",".venv"}
SECRET=re.compile(r"(^\.|secret|credential|token|password|private[_-]?key|id_rsa|id_ed25519|\.pem$|\.p12$|\.key$|\.env)",re.I)
SAFE_EXT={".c",".h",".cpp",".hpp",".cc",".swift",".m",".mm",".s",".asm",".v",".sv",".vhd",".vhdl",".py",".js",".ts",".tsx",".jsx",".html",".css",".md",".txt",".json",".toml",".yaml",".yml",".sh",".rs",".go",".java",".kt",".log",".xml",".csv",".rb"}
def now(): return dt.datetime.now(dt.timezone.utc).isoformat()
def read_json(p): return json.loads(p.read_text())
def doctor():
    paths={t:bool(shutil.which(t)) for t in TOOLS}
    h=snapshot()
    return {"observed_at":now(),"host":h["host"],"build_processes":h["build_processes"],"tools_detected":paths,"available_recipes":list(RECIPES),"mode":"local_read_only"}
def route(intent):
    reg=read_json(ROOT/"plugins.json")
    if intent not in reg["routes"]: raise ValueError("Unknown intent; use routes")
    r=dict(reg["routes"][intent]); h=snapshot()["host"]
    r["intent"]=intent; r["heavy_build_gate"]=h["gate"]; r["connector_availability"]="advertised only; execute via authorized ChatGPT tools"
    return r
def project_checkout(name,checkout):
    from oracle import project_policy,checkout_info
    conf=read_json(ROOT/"config.json"); policy=read_json(ROOT/"protocol.json")
    p=Path(checkout).expanduser().resolve(strict=True)
    if name.casefold()=="oracle":
        if p!=ROOT: raise ValueError("ORACLE checkout must be its own exact root")
        repo="RetroShopPT/ORACLE-MATRIX-GRID"
        # The exact self checkout is safe even if cloned outside default discovery roots.
        conf={**conf,"local_roots":[str(ROOT)]}
    else:
        info=project_policy(conf,policy,name); repo=info["repo"]
        if not repo: raise ValueError("Repository mapping pending")
    checkout_info(conf,repo,str(p))
    return p,repo
def checked_file(root,relative,limit=LIMIT):
    p=Path(relative)
    if p.is_absolute() or not p.parts or any(x in (".","..") or SECRET.search(x) for x in p.parts):
        raise ValueError("Use a non-sensitive relative file path")
    target=root/p
    if target.resolve(strict=True)!=target or not target.is_file(): raise ValueError("Noncanonical or nonregular path")
    if target.stat().st_size>limit: raise ValueError("File exceeds safe local recipe limit")
    return target
def secure_open(root,relative,limit=LIMIT):
    # Open via directory FDs with no symlink following; reject path swaps and special files.
    target=checked_file(root,relative,limit)
    fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        parts=Path(relative).parts
        for part in parts[:-1]:
            child=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd); os.close(fd); fd=child
        file_fd=os.open(parts[-1],os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
        s=os.fstat(file_fd)
        if not stat.S_ISREG(s.st_mode) or s.st_size>limit: os.close(file_fd); raise ValueError("Unsafe file or size changed")
        return os.fdopen(file_fd,"rb")
    finally: os.close(fd)
def git_summary(root):
    env={**os.environ,"GIT_OPTIONAL_LOCKS":"0"}
    def run(*a): return subprocess.run(["git","-C",str(root),*a],env=env,capture_output=True,text=True,timeout=12,check=True).stdout.strip()
    status=run("status","--porcelain","--untracked-files=no")
    return {"branch":run("rev-parse","--abbrev-ref","HEAD"),"commit":run("rev-parse","HEAD"),"tracked_changed_entries":len(status.splitlines()),"unstaged_shortstat":run("diff","--shortstat","--no-ext-diff"),"staged_shortstat":run("diff","--cached","--shortstat","--no-ext-diff"),"untracked":"not scanned"}
def source_summary(root,max_items=10000,seconds=4):
    c=Counter(); n=0; deadline=time.monotonic()+seconds; truncated=False
    for path,dirs,files in os.walk(root,followlinks=False):
        dirs[:]=[d for d in dirs if d not in SKIP and not SECRET.search(d) and not (Path(path)/d).is_symlink()]
        for name in files:
            if time.monotonic()>deadline or n>=max_items: truncated=True; break
            n+=1
            if SECRET.search(name) or (Path(path)/name).is_symlink(): continue
            ext=Path(name).suffix.lower()
            if ext in SAFE_EXT: c[ext]+=1
        if truncated: break
    return {"source_counts":dict(c),"entries_examined":n,"truncated":truncated,"limit":max_items}
def file_recipe(root,relative,recipe):
    limit=4*1024**2 if recipe=="json-summary" else LIMIT
    with secure_open(root,relative,limit) as f:
        # A concurrent writer cannot make us consume unlimited data.
        data=f.read(limit+1)
    if len(data)>limit: raise ValueError("File grew beyond limit")
    if recipe=="file-hash": return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
    if recipe=="json-summary":
        j=json.loads(data); return {"bytes":len(data),"top_type":type(j).__name__,"top_count":len(j) if isinstance(j,(dict,list)) else None,"values_transferred":False}
    lines=data.decode("utf-8",errors="replace").splitlines()
    patterns={"error":r"\b(error|fatal)\b","warning":r"\bwarning\b","failed":r"\b(failed|failure)\b","passed":r"\b(passed|success)\b"}
    return {"bytes":len(data),"lines":len(lines),"keyword_line_counts":{k:sum(bool(re.search(p,l,re.I)) for l in lines) for k,p in patterns.items()},"raw_lines_transferred":False,"note":"Keyword counts are not verified test results."}
def connect(path):
    path.parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(path,timeout=5); os.chmod(path,0o600)
    db.execute("CREATE TABLE IF NOT EXISTS runs(id INTEGER PRIMARY KEY, ts TEXT, repo TEXT, recipe TEXT, status TEXT, elapsed_ms INTEGER, input_bytes INTEGER, output_bytes INTEGER)")
    return db
def log_run(db,repo,recipe,status,elapsed,input_bytes,output_bytes):
    with db: db.execute("INSERT INTO runs(ts,repo,recipe,status,elapsed_ms,input_bytes,output_bytes) VALUES(?,?,?,?,?,?,?)",(now(),repo,recipe,status,elapsed,input_bytes,output_bytes))
def learning(db):
    rows=db.execute("SELECT recipe,COUNT(*),SUM(status='passed'),ROUND(AVG(elapsed_ms),1),SUM(input_bytes),SUM(output_bytes) FROM runs GROUP BY recipe ORDER BY recipe")
    return [{"recipe":r[0],"observations":r[1],"successful":r[2],"mean_elapsed_ms":r[3],"measured_input_bytes":r[4],"measured_compact_output_bytes":r[5]} for r in rows]
def run_recipe(name,checkout,recipe,relative=None):
    p,repo=project_checkout(name,checkout)
    if recipe not in RECIPES: raise ValueError("Unknown recipe")
    if recipe in ("log-summary","json-summary","file-hash") and not relative: raise ValueError("Explicit relative file required")
    STATE.mkdir(exist_ok=True)
    with (STATE/"worker.lock").open("a") as lock:
        try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: raise ValueError("ORACLE worker active")
        start=time.monotonic(); out={}; status="failed"
        try:
            if recipe=="git-summary": out=git_summary(p)
            elif recipe=="source-summary": out=source_summary(p)
            else: out=file_recipe(p,relative,recipe)
            status="passed"; return out
        finally:
            elapsed=round((time.monotonic()-start)*1000)
            output_bytes=len(json.dumps(out).encode())
            db=connect(STATE/"host-learning.sqlite3")
            try: log_run(db,repo,recipe,status,elapsed,out.get("bytes",0),output_bytes)
            finally: db.close()
def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__); sp=ap.add_subparsers(dest="cmd",required=True)
    sp.add_parser("doctor"); sp.add_parser("routes"); sp.add_parser("learn")
    r=sp.add_parser("route"); r.add_argument("intent")
    r=sp.add_parser("run"); r.add_argument("recipe",choices=RECIPES); r.add_argument("--project",required=True); r.add_argument("--checkout",required=True); r.add_argument("--file")
    r=sp.add_parser("export"); r.add_argument("--drive",required=True,type=Path)
    a=ap.parse_args(argv)
    if a.cmd=="doctor": out=doctor()
    elif a.cmd=="routes": out=read_json(ROOT/"plugins.json")
    elif a.cmd=="route": out=route(a.intent)
    elif a.cmd=="run": out=run_recipe(a.project,a.checkout,a.recipe,a.file)
    else:
        db=connect(STATE/"host-learning.sqlite3")
        try: out={"observations":learning(db),"note":"Measured local operations only; output size is not a measured ChatGPT token saving. No automatic self-modification or model training."}
        finally: db.close()
        if a.cmd=="export":
            path=a.drive.expanduser()
            if path.name!="XTREME Development Orchestrator" or not path.is_dir(): raise ValueError("Dedicated Drive folder required")
            text="# ORACLE Host Intelligence\n\n"+json.dumps({"doctor":doctor(),"learning":out,"routes":read_json(ROOT/"plugins.json")},indent=2)+"\n"
            atomic(STATE/"HOST-INTELLIGENCE.md",text); atomic(path/"HOST-INTELLIGENCE.md",text)
    print(json.dumps(out,ensure_ascii=False,indent=2))
if __name__=="__main__": main()

