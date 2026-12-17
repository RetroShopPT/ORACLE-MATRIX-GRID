#!/usr/bin/env python3
"""Bounded local committed-code inspection and project-scoped symbol metadata, no source execution."""
import argparse, ast, datetime as dt, hashlib, json, os, re, shutil, sqlite3, subprocess
from pathlib import Path
from orchestrator import ROOT,MIN_FREE_GIB,GIB
from host_engine import SECRET,project_checkout
HOME=ROOT/"state"/"olie"
LANG={".py":"python",".swift":"swift",".c":"c",".h":"c-header",".cpp":"cpp",".hpp":"cpp-header",".cc":"cpp",".rs":"rust",".v":"verilog",".sv":"systemverilog",".vhd":"vhdl",".vhdl":"vhdl",".asm":"assembly",".s":"assembly",".js":"javascript",".ts":"typescript"}
LIMIT=64*1024
def now():return dt.datetime.now(dt.timezone.utc).isoformat()
def permitted(path):
    p=Path(path)
    return not p.is_absolute() and bool(p.parts) and all(x not in (".","..") and not SECRET.search(x) for x in p.parts) and p.suffix.lower() in LANG
def committed_blob(root,commit,relative):
    if not permitted(relative):raise ValueError("Use a permitted relative source path")
    git=["git","-C",str(root)]
    data=subprocess.check_output([*git,"ls-tree","-z",commit,"--",":(literal)"+relative],timeout=5)
    entries=[x for x in data.split(b"\0") if x]
    if len(entries)!=1:raise ValueError("Exact tracked file required")
    meta,name=entries[0].split(b"\t",1);mode,kind,oid=meta.decode().split()
    if name.decode()!=relative or mode not in ("100644","100755") or kind!="blob":raise ValueError("Regular tracked source blob required")
    size=int(subprocess.check_output([*git,"cat-file","-s",oid],timeout=5))
    if size>LIMIT:raise ValueError("Source exceeds bounded file size")
    raw=subprocess.check_output([*git,"cat-file","blob",oid],timeout=5)
    if len(raw)!=size:raise ValueError("Unexpected blob size")
    if re.search(rb"-----BEGIN [A-Z ]*PRIVATE KEY-----|\b(?:ghp_|github_pat_|sk-[A-Za-z0-9_-]{20,}|AKIA[A-Z0-9]{16})",raw):raise ValueError("Possible credential material")
    return raw,oid
def analyze(raw,lang):
    text=raw.decode("utf-8",errors="strict")
    result={"language":lang,"bytes":len(raw),"lines":len(text.splitlines()),"sha256":hashlib.sha256(raw).hexdigest(),"symbols":[]}
    if lang=="python":
        try:tree=ast.parse(text)
        except (SyntaxError,ValueError,RecursionError):return {**result,"method":"python_ast","status":"parse_failed"}
        nodes=list(ast.walk(tree));syms=[{"name":n.name,"kind":"class" if isinstance(n,ast.ClassDef) else "function","line":n.lineno} for n in nodes if isinstance(n,(ast.ClassDef,ast.FunctionDef,ast.AsyncFunctionDef))]
        result.update(method="python_ast",status="parsed",functions=sum(isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) for n in nodes),classes=sum(isinstance(n,ast.ClassDef) for n in nodes),imports=sum(isinstance(n,(ast.Import,ast.ImportFrom)) for n in nodes),symbols=sorted(syms,key=lambda x:x["line"])[:100],symbols_truncated=len(syms)>100)
    else:
        # Non-Python languages: lexical declarations only, never assert full syntax or semantics.
        pattern=r"^\s*(?:(?:public|private|internal|static|final|export|pub)\s+)*(class|struct|enum|func|fn|module|entity|interface|function)\s+([A-Za-z_][A-Za-z_0-9]*)"
        syms=[]
        for i,line in enumerate(text.splitlines(),1):
            m=re.match(pattern,line)
            if m:syms.append({"name":m[2],"kind":m[1],"line":i})
        result.update(method="lexical_declaration_candidates",status="heuristic_only",symbols=syms[:100],symbols_truncated=len(syms)>100)
    return result
def connect(path=None):
    if path is None:path=HOME/"code-metadata.sqlite3"
    path.parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(path,timeout=5);os.chmod(path,0o600)
    db.execute("CREATE TABLE IF NOT EXISTS files(project TEXT,commit_id TEXT,path TEXT,created TEXT,payload TEXT,PRIMARY KEY(project,commit_id,path))")
    return db
def inspect(project,checkout,paths,record=False):
    if not 1<=len(paths)<=5 or len(set(paths))!=len(paths):raise ValueError("Select 1..5 distinct source files")
    root,repo=project_checkout(project,checkout)
    commit=subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True,timeout=5).strip()
    files=[]
    for path in paths:
        raw,oid=committed_blob(root,commit,path)
        files.append({"path":path,"blob":oid,**analyze(raw,LANG[Path(path).suffix.lower()])})
    if record:
        if shutil.disk_usage(HOME).free<MIN_FREE_GIB*GIB:raise ValueError("Disk floor blocks metadata persistence")
        with connect() as db:
            for item in files:db.execute("INSERT OR REPLACE INTO files VALUES(?,?,?,?,?)",(project,commit,item["path"],now(),json.dumps(item,ensure_ascii=False)))
    return {"project":project,"repo":repo,"commit":commit,"files":files,"metadata_recorded":record,"source_executed":False,"source_text_returned":False}
def search(project,commit,query):
    if not query.strip() or len(query)>80:raise ValueError("Bounded symbol query required")
    if not re.fullmatch(r"[a-f0-9]{40,64}",commit):raise ValueError("Exact commit required")
    p=HOME/"code-metadata.sqlite3";out=[]
    if p.is_file():
        with sqlite3.connect(p.resolve().as_uri()+"?mode=ro",uri=True,timeout=3) as db:
            for path,payload in db.execute("SELECT path,payload FROM files WHERE project=? AND commit_id=? ORDER BY path LIMIT 100",(project,commit)):
                for s in json.loads(payload)["symbols"]:
                    if query.casefold() in s["name"].casefold():out.append({"path":path,**s})
                    if len(out)>=20:return {"project":project,"commit":commit,"matches":out}
    return {"project":project,"commit":commit,"matches":out}
def metrics():
    p=HOME/"code-metadata.sqlite3"
    if not p.is_file():return {"files":0,"projects":0}
    with sqlite3.connect(p.resolve().as_uri()+"?mode=ro",uri=True,timeout=3) as db:
        n,projects=db.execute("SELECT COUNT(*),COUNT(DISTINCT project) FROM files").fetchone()
    return {"files":n,"projects":projects,"note":"Stored structural metadata only, not source contents"}
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);sp=p.add_subparsers(dest="cmd",required=True)
    x=sp.add_parser("inspect");x.add_argument("--project",required=True);x.add_argument("--checkout",required=True);x.add_argument("--file",action="append",required=True);x.add_argument("--record",action="store_true")
    x=sp.add_parser("search");x.add_argument("--project",required=True);x.add_argument("--commit",required=True);x.add_argument("query")
    sp.add_parser("metrics");a=p.parse_args(argv)
    if a.cmd=="inspect":out=inspect(a.project,a.checkout,a.file,a.record)
    elif a.cmd=="search":out=search(a.project,a.commit,a.query)
    else:out=metrics()
    print(json.dumps(out,ensure_ascii=False,indent=2))
if __name__=="__main__":main()
