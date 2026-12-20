"""Local persistent project catalog and manually reviewed factual knowledge.

No model calls, filesystem scanning, code ingestion, external transfer or training.
"""
import argparse
import hashlib
import json
import re
import sqlite3
from pathlib import Path
from contextlib import closing

REPO = re.compile(r"[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}")
SHA = re.compile(r"[a-f0-9]{40}")
SECRET = re.compile(r"-----BEGIN .*PRIVATE KEY-----|\b(?:ghp_|github_pat_|sk-[A-Za-z0-9_-]{16,}|AKIA[A-Z0-9]{16})|\b(?:api[_-]?key|password|access[_-]?token|secret)\s*[:=]", re.I)
MAX_REPOS = 200
MAX_FACTS = 500
MAX_INPUT = 512 * 1024


def connect(path):
    path = Path(path)
    if path.is_symlink() or not path.parent.is_dir():
        raise ValueError("Use an existing private local directory, not a symlink")
    if not path.exists():
        import os
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(fd)
    if not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError("Unsafe ledger")
    if path.stat().st_size > 16 * 1024 * 1024:
        raise ValueError("Ledger budget exceeded")
    db = sqlite3.connect(path, timeout=3)
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA max_page_count=4096")
    db.executescript("""
      CREATE TABLE IF NOT EXISTS projects(
        repo TEXT PRIMARY KEY, branch TEXT NOT NULL, visibility TEXT NOT NULL,
        readme_blob TEXT, manifest_digest TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS facts(
        id TEXT PRIMARY KEY, repo TEXT NOT NULL REFERENCES projects(repo),
        source_commit TEXT NOT NULL, source_path TEXT NOT NULL,
        topic TEXT NOT NULL, fact TEXT NOT NULL, reviewed INTEGER NOT NULL CHECK(reviewed=1));
    """)
    return db


def ingest_manifest(db, manifest, *, approved=False):
    """Import only catalog metadata from an operator-approved local manifest."""
    if approved is not True:
        raise PermissionError("Explicit local approval required")
    if manifest.get("schema_version") != 1:
        raise ValueError("Unknown schema")
    rows = manifest.get("repositories")
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_REPOS:
        raise ValueError("Catalog budget")
    parsed = []
    for r in rows:
        repo, branch, vis = (r.get(k) for k in ("repository", "default_branch", "visibility"))
        blob = r.get("readme_blob_sha")
        if not isinstance(repo, str) or not REPO.fullmatch(repo) or any(x in (".","..") for x in repo.split("/")):
            raise ValueError("Invalid repository")
        if not isinstance(branch, str) or not re.fullmatch(r"[A-Za-z0-9_./-]{1,160}", branch):
            raise ValueError("Invalid branch")
        if vis not in ("public", "private", "internal"):
            raise ValueError("Invalid visibility")
        if blob is not None and (not isinstance(blob, str) or not SHA.fullmatch(blob)):
            raise ValueError("Invalid blob SHA")
        parsed.append((repo, branch, vis, blob))
    if len({r[0].casefold() for r in parsed}) != len(parsed):
        raise ValueError("Duplicate repositories")
    digest = hashlib.sha256(json.dumps(sorted(parsed),separators=(",",":")).encode()).hexdigest()
    with db:
        db.executemany("INSERT INTO projects VALUES(?,?,?,?,?) ON CONFLICT(repo) DO UPDATE SET branch=excluded.branch, visibility=excluded.visibility, readme_blob=excluded.readme_blob, manifest_digest=excluded.manifest_digest",
                       [(*r,digest) for r in parsed])
    return {"status":"catalog_persisted","projects":len(parsed),"digest":digest,"training":False}


def add_reviewed_facts(db, rows, *, approved=False):
    """Accept only manually reviewed summaries, never arbitrary repo contents."""
    if approved is not True:
        raise PermissionError("Explicit local approval required")
    if not isinstance(rows,list) or not 1 <= len(rows) <= MAX_FACTS:
        raise ValueError("Fact budget")
    data=[]
    for r in rows:
        if set(r) != {"repo","source_commit","source_path","topic","fact","reviewed","classification"} or r["reviewed"] is not True or r["classification"] != "local_only":
            raise ValueError("Review/classification required")
        repo, commit, path, topic, fact = (r[k] for k in ("repo","source_commit","source_path","topic","fact"))
        if not all(isinstance(x,str) for x in (repo,commit,path,topic,fact)):
            raise ValueError("Invalid values")
        if not REPO.fullmatch(repo) or not SHA.fullmatch(commit) or not db.execute("SELECT 1 FROM projects WHERE repo=?",(repo,)).fetchone():
            raise ValueError("Unknown project or commit format")
        if not re.fullmatch(r"[A-Za-z0-9_./-]{1,180}",path) or path.startswith("/") or ".." in path.split("/") or not path.lower().endswith((".md",".rst",".txt")):
            raise ValueError("Only reviewed documentation references")
        if not 1 <= len(topic.strip()) <= 80 or not 1 <= len(fact.strip()) <= 600 or SECRET.search(topic+" "+fact):
            raise ValueError("Unsafe or oversized fact")
        digest=hashlib.sha256(json.dumps([repo,commit,path,topic,fact],ensure_ascii=False).encode()).hexdigest()
        data.append((digest,repo,commit,path,topic,fact,1))
    with db:
        count=db.execute("SELECT COUNT(*) FROM facts").fetchone()[0]
        if count+len(data)>5000:
            raise ValueError("Ledger fact budget")
        before=db.total_changes
        db.executemany("INSERT OR IGNORE INTO facts VALUES(?,?,?,?,?,?,?)",data)
        added=db.total_changes-before
    return {"status":"reviewed_facts_persisted","added":added,"training":False}


def retrieve(db, repo, commit, query):
    """Evidence must match independently verified current repository commit."""
    if not isinstance(commit,str) or not SHA.fullmatch(commit) or not isinstance(query,str) or not 1 <= len(query) <= 350:
        raise ValueError("Current commit and bounded question required")
    words=set(re.findall(r"\w+",query.casefold())[:12])
    rows=db.execute("SELECT id,source_path,topic,fact FROM facts WHERE repo=? AND source_commit=?",(repo,commit)).fetchall()
    scored=[]
    for id_,path,topic,fact in rows:
        score=len(words & set(re.findall(r"\w+",(topic+" "+fact).casefold())))
        if score: scored.append((score,id_,path,topic,fact))
    scored.sort(key=lambda x:(-x[0],x[1]))
    evidence=[{"id":x[1],"repo":repo,"commit":commit,"path":x[2],"topic":x[3],"fact":x[4]} for x in scored[:5]]
    return {"status":"retrieved" if evidence else "insufficient_evidence","evidence":evidence,"training":False,"note":"Operator-reviewed summaries; commit format checked, source truth requires independent verification."}


def status(db):
    return {"projects":db.execute("SELECT COUNT(*) FROM projects").fetchone()[0],
            "reviewed_facts":db.execute("SELECT COUNT(*) FROM facts").fetchone()[0],
            "model_training_verified":False}


def load(path):
    with open(path,"rb") as f: data=f.read(MAX_INPUT+1)
    if len(data)>MAX_INPUT: raise ValueError("Input budget")
    return json.loads(data)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db",required=True,type=Path)
    sub=parser.add_subparsers(dest="action",required=True)
    for action in ("import-catalog","import-reviewed-facts"):
        p=sub.add_parser(action);p.add_argument("input",type=Path);p.add_argument("--approve-local",action="store_true",required=True)
    sub.add_parser("status")
    p=sub.add_parser("retrieve");p.add_argument("repo");p.add_argument("commit");p.add_argument("query")
    a=parser.parse_args()
    with closing(connect(a.db)) as db:
        if a.action=="import-catalog": out=ingest_manifest(db,load(a.input),approved=a.approve_local)
        elif a.action=="import-reviewed-facts": out=add_reviewed_facts(db,load(a.input),approved=a.approve_local)
        elif a.action=="retrieve": out=retrieve(db,a.repo,a.commit,a.query)
        else: out=status(db)
    print(json.dumps(out,ensure_ascii=False))


if __name__=="__main__":
    main()
