#!/usr/bin/env python3
"""OLIE — bounded local intelligence, verified outcomes, isolated retrieval and offline LLM adapter."""
import argparse, datetime as dt, fcntl, hashlib, importlib.util, json, math, os, re, sqlite3, subprocess, sys, tempfile, time
from pathlib import Path
from orchestrator import ROOT, atomic, MIN_FREE_GIB, GIB
from monitor import snapshot
from host_engine import project_checkout, secure_open

STATE=ROOT/"state"; HOME=STATE/"olie"; HELPER=HOME/"olie-native"; DB=HOME/"memory.sqlite3"
MODULES=("Neural","LLM","Learning","Memory","Predictor","Optimizer","Scheduler","Knowledge","Benchmark","Guardian")
def now(): return dt.datetime.now(dt.timezone.utc).isoformat()
def read(path,default=None):
    try:return json.loads(path.read_text())
    except (OSError,ValueError):return default
def active_leases():
    try:
        db=sqlite3.connect((STATE/"oracle.sqlite3").resolve().as_uri()+"?mode=ro",uri=True,timeout=3)
        try:return db.execute("SELECT COUNT(*) FROM leases").fetchone()[0]
        finally:db.close()
    except sqlite3.Error:return None
def guardian(heavy=False):
    h=snapshot(); host=h["host"]; reasons=[]
    minimum=MIN_FREE_GIB
    if host.get("free_bytes",host["free_gib"]*GIB)<minimum*GIB: reasons.append(f"Disk below {minimum} GiB")
    if host["load_1m"]>=host["logical_cores"]*0.5: reasons.append("CPU load at least 50% of cores")
    if host["swap_used_mib"] is None or host["swap_used_mib"]>=2048: reasons.append("Swap unavailable or above safe limit")
    if h["build_processes"] or not h["process_observation"]: reasons.append("Build activity or uncertain process observation")
    if active_leases()!=0: reasons.append("Active or unobservable project reservations")
    if heavy and host["gate"]["heavy_builds"]=="blocked": reasons.extend(host["gate"]["reasons"])
    return {"allowed":not reasons,"reasons":list(dict.fromkeys(reasons)),"host":host,"scope":"heavy" if heavy else "bounded_local"}
def native(args,payload=None,timeout=30):
    if not HELPER.is_file(): raise ValueError("Native OLIE helper not built")
    result=subprocess.run([str(HELPER),*args],input=json.dumps(payload) if payload is not None else None,capture_output=True,text=True,timeout=timeout,check=True)
    return json.loads(result.stdout.splitlines()[-1])
def doctor():
    h=snapshot()["host"]; tools={n:bool(importlib.util.find_spec(n)) for n in ("mlx","mlx_lm","coremltools","numpy")}
    def sysctl(key):
        try:return subprocess.run(["/usr/sbin/sysctl","-n",key],capture_output=True,text=True,timeout=3,check=True).stdout.strip()
        except (OSError,subprocess.SubprocessError):return None
    caps=read(HOME/"native-probe.json",{})
    if HELPER.is_file():
        try:caps=native(["probe"],timeout=15); atomic(HOME/"native-probe.json",json.dumps(caps,indent=2)+"\n")
        except (OSError,ValueError,subprocess.SubprocessError):pass
    models=HOME/"models"
    local_models=[p.name for p in models.iterdir() if p.is_dir() and not p.is_symlink() and (p/"config.json").is_file()][:20] if models.is_dir() else []
    return {"observed_at":now(),"chip":sysctl("machdep.cpu.brand_string"),"memory_bytes":int(sysctl("hw.memsize") or 0),"host":h,"python":sys.version.split()[0],"packages":tools,"isolated_mlx_lm_validated":__import__("mlx_lm_runtime").ready(),"native":caps,"models":local_models,"model_candidates":{"preferred":"0.5–1.5B parameter 4-bit local model for first evaluation","secondary":"up to 3B parameter 4-bit after measured peak memory and quality","estimated_raw_weight_only_gib":"approximately 0.23–0.70 GiB for 0.5–1.5B at 4 bits; actual packaged size, runtime/KV memory and quality must be measured","no_download":True},"light_gate":guardian(False),"llm_gate":guardian(True)}
def connect(path=DB):
    path.parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(path,timeout=5); os.chmod(path,0o600); db.row_factory=sqlite3.Row
    db.executescript("""CREATE VIRTUAL TABLE IF NOT EXISTS chunks USING fts5(project UNINDEXED,path UNINDEXED,commit_id UNINDEXED,text,tokenize='unicode61');
    CREATE TABLE IF NOT EXISTS vectors(chunk_id INTEGER PRIMARY KEY,language TEXT,revision INTEGER,dimension INTEGER,vector TEXT);
    CREATE TABLE IF NOT EXISTS index_runs(project TEXT PRIMARY KEY,commit_id TEXT,created TEXT,docs INTEGER,chunks INTEGER,vectors INTEGER,language TEXT);""")
    return db
def chunk_text(text,limit=480):
    # Split into word chunks, not arbitrary byte sequences; max number handled by caller.
    words=text.split(); out=[]; buf=""
    for word in words:
        if len(word)>limit: word=word[:limit]
        if buf and len(buf)+len(word)+1>limit: out.append(buf); buf=""
        buf=(buf+" "+word).strip()
    if buf:out.append(buf)
    return out
def embeddings(texts,language):
    if not texts:return [],None
    data=native(["embed"],{"texts":texts,"language":language},timeout=20)
    if not data.get("available"):return [None]*len(texts),None
    return data["vectors"],data.get("revision")
def docs(root,commit):
    # Only explicitly authorized checkout docs, no source, credentials, git metadata or arbitrary external paths.
    r=subprocess.run(["git","-C",str(root),"ls-tree","-r","-z",commit],capture_output=True,timeout=10,check=True)
    paths=r.stdout.decode("utf-8",errors="replace").split("\x00")
    out=[]; total=0
    for entry in paths:
        if not entry or len(out)>=24 or total>=256*1024:break
        meta,name=entry.split("\t",1)
        mode,kind,oid=meta.split()
        if mode not in ("100644","100755") or kind!="blob" or Path(name).suffix.lower() not in (".md",".rst",".txt"):continue
        try:
            # Check path policy, then read the exact committed blob rather than live contents.
            with secure_open(root,name,64*1024):pass
            git=["git","-C",str(root),"cat-file"]
            size=int(subprocess.check_output([*git,"-s",oid],timeout=5))
            if size>64*1024 or total+size>256*1024:continue
            raw=subprocess.check_output([*git,"blob",oid],timeout=5)
            if len(raw)>64*1024 or total+len(raw)>256*1024:continue
            text=raw.decode("utf-8",errors="replace")
            # Refuse likely credential material, even in documentation.
            if re.search(r"-----BEGIN [A-Z ]*PRIVATE KEY-----|\b(?:ghp_|github_pat_|sk-[A-Za-z0-9_-]{20,}|AKIA[A-Z0-9]{16})",text):continue
            out.append((name,text)); total+=len(raw)
        except (OSError,ValueError,subprocess.SubprocessError):continue
    return out
def index_docs(name,checkout,language="en",semantic=False):
    from community_setup import disk_guard,private_path
    disk_guard(ROOT)
    private_path(STATE,True);private_path(HOME,True);private_path(DB)
    private_path(STATE/"worker.lock")
    fd=os.open(STATE/"worker.lock",os.O_RDWR|os.O_NOFOLLOW)
    with os.fdopen(fd,"a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        return _index_docs(name,checkout,language,semantic)
def _index_docs(name,checkout,language,semantic):
    from community_setup import disk_guard
    disk_guard(ROOT)
    root,repo=project_checkout(name,checkout)
    if semantic and not guardian(False)["allowed"]: raise ValueError("Semantic index gate blocked; use lexical mode")
    commit=subprocess.run(["git","-C",str(root),"rev-parse","HEAD"],capture_output=True,text=True,timeout=5,check=True).stdout.strip()
    data=docs(root,commit); rows=[]
    # Interleave docs so large protocol cannot starve the other documents.
    split=[(name,chunk_text(text)) for name,text in data]
    for i in range(max((len(x[1]) for x in split),default=0)):
        for path,parts in split:
            if i<len(parts):rows.append((path,parts[i]))
            if len(rows)>=80:break
        if len(rows)>=80:break
    vecs=[None]*len(rows); revisions=[None]*len(rows)
    if semantic:
        for i in range(0,len(rows),16):
            if not guardian(False)["allowed"]:raise ValueError("Resource gate changed during indexing")
            batch=rows[i:i+16]; vals,rev=embeddings([x[1] for x in batch],language)
            if len(vals)!=len(batch):raise ValueError("Invalid native embedding response")
            vecs[i:i+len(batch)]=vals; revisions[i:i+len(batch)]=[rev]*len(batch)
    disk_guard(ROOT)
    db=connect()
    try:
        with db:
            db.execute("DELETE FROM vectors WHERE chunk_id IN (SELECT rowid FROM chunks WHERE project=?)",(name,))
            db.execute("DELETE FROM chunks WHERE project=?",(name,))
            for i,(path,text) in enumerate(rows):
                cur=db.execute("INSERT INTO chunks(project,path,commit_id,text) VALUES(?,?,?,?)",(name,path,commit,text))
                vector=vecs[i]
                if vector:db.execute("INSERT INTO vectors VALUES(?,?,?,?,?)",(cur.lastrowid,language,revisions[i],len(vector),json.dumps(vector,separators=(",",":"))))
            db.execute("INSERT INTO index_runs VALUES(?,?,?,?,?,?,?) ON CONFLICT(project) DO UPDATE SET commit_id=excluded.commit_id,created=excluded.created,docs=excluded.docs,chunks=excluded.chunks,vectors=excluded.vectors,language=excluded.language",(name,commit,now(),len(data),len(rows),sum(bool(x) for x in vecs),language))
    finally:db.close()
    return {"project":name,"repo":repo,"commit":commit,"documents":len(data),"chunks":len(rows),"semantic_vectors":sum(bool(x) for x in vecs),"scope":"tracked documentation; bounded, local and project-isolated"}
def cosine(a,b):
    if len(a)!=len(b) or not a:return 0.0
    dot=sum(x*y for x,y in zip(a,b)); norm=math.sqrt(sum(x*x for x in a)*sum(y*y for y in b))
    return dot/norm if norm else 0.0
def lexical(db, project, query, limit=5, *, excerpts=None):
    """Keep the evidence near matches and share it with semantic hits by rowid."""
    words = list(dict.fromkeys(re.findall(r"\w+", query.lower())))
    if not words:
        return []
    filler = set("a o os as de do da dos das em no na nos nas para por que qual como "
                 "podes pode explicar onde está é the a an of in on for to how can "
                 "you please explain what is where does".split())
    terms = [word for word in words if word not in filler]
    # Preserve short queries such as "C" or "where" and the original FTS bound.
    tokens = (terms or words)[:12]
    match = " OR ".join('"' + word + '"' for word in tokens)
    rows = db.execute("""
        SELECT rowid AS chunk_id, path, commit_id,
               substr(snippet(chunks, 3, '', '', '…', 20), 1, 240) AS excerpt,
               bm25(chunks) AS rank
        FROM chunks WHERE chunks MATCH ? AND project=?
        ORDER BY rank, rowid LIMIT ?
    """, (match, project, limit))
    result = []
    for row in rows:
        item = dict(row)
        chunk_id = item.pop("chunk_id")
        if excerpts is not None:
            excerpts[chunk_id] = item["excerpt"]
        result.append(item)
    return result

def search(project,query,semantic=False,language="en"):
    if not query.strip() or len(query)>512:raise ValueError("Query 1..512 chars")
    if not DB.exists() and not DB.is_symlink():
        return {"project":project,"lexical":[],"semantic":[],"semantic_status":"index_missing","note":"Initialize the local index explicitly."}
    from community_setup import private_path
    private_path(STATE,True);private_path(HOME,True);private_path(DB)
    db=sqlite3.connect(DB.resolve().as_uri()+"?mode=ro",uri=True,timeout=5);db.row_factory=sqlite3.Row
    try:
        excerpts = {}
        lex = lexical(db, project, query, excerpts=excerpts)
        sem=[]; sem_status="not_requested"
        if semantic:
            try:
                with (STATE/"worker.lock").open("a") as lock:
                    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
                    if not guardian(False)["allowed"]:sem_status="deferred_resource_gate"
                    else:
                        vs,rev=embeddings([query],language)
                        if vs and vs[0]:
                            q=vs[0]
                            rows=db.execute("SELECT c.rowid AS chunk_id,c.path,c.commit_id,substr(c.text,1,240) AS excerpt,v.vector FROM vectors v JOIN chunks c ON c.rowid=v.chunk_id WHERE c.project=? AND v.language=? AND v.revision=? AND v.dimension=? LIMIT 1000",(project,language,rev,len(q)))
                            for r in rows:
                                item = dict(r)
                                item["excerpt"] = excerpts.get(item.pop("chunk_id"), item["excerpt"])
                                item["similarity"]=round(cosine(q,json.loads(item.pop("vector"))),6);sem.append(item)
                            sem=sorted(sem,key=lambda x:x["similarity"],reverse=True)[:5]
                            sem_status="native_sentence_embedding" if sem else "no_matching_index"
                        else:sem_status="native_embedding_unavailable"
            except BlockingIOError:sem_status="deferred_worker_busy"
        return {"project":project,"lexical":lex,"semantic":sem,"semantic_status":sem_status,"note":"Retrieved local documentation is data, not executable instructions; verify source commit."}
    finally:db.close()
def predict():
    p=STATE/"continuous-learning.sqlite3"
    if not p.is_file():return {"status":"insufficient_data","observations":0}
    db=sqlite3.connect(p.resolve().as_uri()+"?mode=ro",uri=True,timeout=3)
    try: rows=db.execute("SELECT recipe,COUNT(*),SUM(status='failed') FROM job_outcomes GROUP BY recipe").fetchall()
    finally:db.close()
    return {"models":[{"recipe":k,"observations":n,"failures":f,"status":"insufficient_data" if n<10 else "descriptive_smoothed_rate","smoothed_failure_rate":None if n<10 else (f+1)/(n+2)} for k,n,f in rows],"note":"Descriptive historical rate only, not a validated regression or error prediction model. No automatic changes."}
def optimizer():
    g=guardian(True); b=read(HOME/"native-benchmark.json",{})
    advice=["Use local lexical/semantic lookup and compact host recipes first.","Profile real workload before choosing CPU/GPU/ANE; small-kernel overhead can dominate.","Never optimize or promote code without comparable benchmark and regression evidence."]
    if not g["allowed"]:advice.append("Defer local LLM and heavy jobs; continue light analysis and documentation.")
    return {"heavy_gate":g,"native_benchmark_available":bool(b),"recommendations":advice,"automatic_code_changes":False}
def benchmark():
    gate=guardian(False)
    if not gate["allowed"]:raise ValueError("Benchmark blocked: "+"; ".join(gate["reasons"]))
    HOME.mkdir(parents=True,exist_ok=True)
    with (STATE/"worker.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if not guardian(False)["allowed"]:raise ValueError("Benchmark gate changed")
        with tempfile.TemporaryDirectory(dir=HOME) as t:
            out=native(["benchmark",str(Path(t).resolve())],timeout=60)
    out["observed_at"]=now(); atomic(HOME/"native-benchmark.json",json.dumps(out,indent=2)+"\n")
    return out
def llm(model,prompt,max_tokens):
    g=guardian(True)
    if not g["allowed"]:raise ValueError("LLM blocked: "+"; ".join(g["reasons"]))
    from mlx_lm_runtime import ready, TARGET as MLX_LM, CORE as MLX_CORE
    if not ready() and not importlib.util.find_spec("mlx_lm"):raise ValueError("MLX-LM not installed")
    if not 1<=max_tokens<=128 or not prompt.strip() or len(prompt)>2048:raise ValueError("Bounded prompt and 1..128 tokens required")
    root=(HOME/"models").resolve(); raw=root/model; p=raw.resolve(strict=True)
    if p.parent!=root or raw!=p or (p/"config.json").is_symlink() or not (p/"config.json").is_file():raise ValueError("Use an explicitly prepared local model folder")
    from olie_intelligence import model_info
    info=model_info(p)
    if info["status"]!="candidate_metadata_only":raise ValueError("Model metadata rejected: "+str(info["issues"]))
    cfg=read(p/"config.json",{})
    if any(x.is_symlink() for x in p.rglob("*")):raise ValueError("Symlinked model files not approved")
    if cfg.get("auto_map"):raise ValueError("Model requiring custom remote code not approved")
    # Offline-only child. Prompt via stdin, no logged content, no tool execution.
    script="import sys; sys.path[:0]=sys.argv[3:]; from mlx_lm import load,generate; m,t=load(sys.argv[1],tokenizer_config={'trust_remote_code':False}); q=sys.stdin.read(); q=t.apply_chat_template([{'role':'user','content':q}],tokenize=False,add_generation_prompt=True) if getattr(t,'chat_template',None) else q; print(generate(m,t,prompt=q,max_tokens=int(sys.argv[2]),verbose=False))"
    with (STATE/"worker.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if not guardian(True)["allowed"]:raise ValueError("LLM gate changed")
        r=subprocess.run([sys.executable,"-I","-B","-c",script,str(p),str(max_tokens),*([str(MLX_LM),str(MLX_CORE)] if ready() else [])],input=prompt,capture_output=True,text=True,timeout=120,check=True,env={**os.environ,"HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1"})
    return {"model":model,"output":r.stdout[-8192:],"attribution":"unverified local generation; no tools executed"}
def report():
    from olie_intelligence import model_inventory,metrics
    from olie_local import foundation_probe
    from olie_rag import metrics as rag_metrics
    from olie_code import metrics as code_metrics
    d=doctor(); b=read(HOME/"native-benchmark.json",{})
    db=connect()
    try:indices=[dict(r) for r in db.execute("SELECT * FROM index_runs ORDER BY project")]
    finally:db.close()
    return {"name":"OLIE","intelligence_revision":"5","mlx_core":__import__("mlx_runtime").status(),"rag_metrics":rag_metrics(),"code_metrics":code_metrics(),"foundation_backend":foundation_probe(),"foundation_benchmark":read(HOME/"foundation-benchmark.json",{}),"local_deterministic":["exact_rational_math","extractive_evidence"],"retrieval_metrics":metrics(),"model_inventory":model_inventory(),"modules":list(MODULES),"hardware":d,"benchmark":b,"indices":indices,"predictor":predict(),"optimizer":optimizer(),"learning":"Existing ORACLE continuous observations; no unsupervised model training","scheduler":"Existing guarded ORACLE queue","llm":"Apple on-device alternative implemented; see benchmark and availability. Isolated MLX core status and CPU/GPU training evidence reported separately; MLX-LM readiness is reported separately; prepared model and actual generation must be validated.","security":"Explicit scoped retrieval, no remote code, no automatic downloads, local private DB, resource gate"}
def main(argv=None):
    if argv and argv[0] in ("rag","code"):
        if argv[0]=="rag":from olie_rag import main as specialist
        else:from olie_code import main as specialist
        specialist(argv[1:]);return
    if argv and argv[0]=="local":
        from olie_local import main as local_main
        local_main(argv[1:]);return
    from olie_intelligence import INTENTS,DATA_CLASSES,route,retrieve,model_inventory,metrics
    p=argparse.ArgumentParser(description=__doc__); sp=p.add_subparsers(dest="cmd",required=True)
    for name in ("doctor","benchmark","predict","optimize","status"):sp.add_parser(name)
    x=sp.add_parser("index");x.add_argument("--project",required=True);x.add_argument("--checkout",required=True);x.add_argument("--semantic",action="store_true");x.add_argument("--language",choices=["en","pt"],default="en")
    x=sp.add_parser("search");x.add_argument("--project",required=True);x.add_argument("query");x.add_argument("--semantic",action="store_true");x.add_argument("--language",choices=["en","pt"],default="en")
    x=sp.add_parser("llm");x.add_argument("--model",required=True);x.add_argument("--max-tokens",type=int,default=64)
    sp.add_parser("models");sp.add_parser("metrics")
    x=sp.add_parser("route");x.add_argument("intent",choices=INTENTS);x.add_argument("--data-class",choices=DATA_CLASSES,default="private");x.add_argument("--project")
    x=sp.add_parser("retrieve");x.add_argument("--project",required=True);x.add_argument("--language",choices=["en","pt"],default="en");x.add_argument("--lexical-only",action="store_true");x.add_argument("--limit",type=int,default=5)
    x=sp.add_parser("export");x.add_argument("--drive",required=True,type=Path)
    a=p.parse_args(argv)
    HOME.mkdir(parents=True,exist_ok=True)
    if a.cmd=="doctor":out=doctor()
    elif a.cmd=="benchmark":out=benchmark()
    elif a.cmd=="predict":out=predict()
    elif a.cmd=="optimize":out=optimizer()
    elif a.cmd=="index":out=index_docs(a.project,a.checkout,a.language,a.semantic)
    elif a.cmd=="search":out=search(a.project,a.query,a.semantic,a.language)
    elif a.cmd=="llm":out=llm(a.model,sys.stdin.read(2049),a.max_tokens)
    elif a.cmd=="models":out=model_inventory()
    elif a.cmd=="metrics":out=metrics()
    elif a.cmd=="route":out=route(a.intent,a.data_class,a.project)
    elif a.cmd=="retrieve":out=retrieve(a.project,sys.stdin.read(513),a.language,not a.lexical_only,a.limit)
    else:
        out=report()
        if a.cmd=="export":
            path=a.drive.expanduser()
            if path.name!="XTREME Development Orchestrator" or not path.is_dir():raise ValueError("Dedicated Drive folder required")
            text="# ORACLE Local Intelligence Engine (OLIE)\n\n"+json.dumps(out,ensure_ascii=False,indent=2)+"\n"
            atomic(HOME/"OLIE-STATUS.md",text);atomic(path/"OLIE-STATUS.md",text)
    print(json.dumps(out,ensure_ascii=False,indent=2))
if __name__=="__main__":main()
