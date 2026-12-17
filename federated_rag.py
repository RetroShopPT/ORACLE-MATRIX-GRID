"""Explicit, read-only local retrieval across bounded project scopes and current commits."""
import argparse,json,sqlite3,subprocess
from pathlib import Path
from olie import DB
from olie_intelligence import retrieve
from host_engine import project_checkout
def head(root):
    return subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True,timeout=5).strip()
def index_commit(project):
    if not DB.is_file():return None
    with sqlite3.connect(DB.resolve().as_uri()+"?mode=ro",uri=True,timeout=3) as db:
        row=db.execute("SELECT commit_id FROM index_runs WHERE project=?",(project,)).fetchone()
        return row[0] if row else None
def federate(scopes,query,semantic=False):
    if not 1<=len(scopes)<=5 or len({n for n,_ in scopes})!=len(scopes):raise ValueError("Select 1..5 distinct explicit projects")
    if not query.strip() or len(query)>350:raise ValueError("Bounded question required")
    evidence=[];status=[]
    for project,path in scopes:
        root,repo=project_checkout(project,path);start=head(root)
        if index_commit(project)!=start:
            status.append({"project":project,"status":"index_missing_or_stale"});continue
        r=retrieve(project,query,"en",semantic,3)
        if head(root)!=start or index_commit(project)!=start or any(x["commit"]!=start for x in r["evidence"]):
            status.append({"project":project,"status":"index_changed"});continue
        status.append({"project":project,"status":"retrieved","hits":len(r["evidence"]),"semantic_status":r["semantic_status"]})
        for row in r["evidence"]:
            evidence.append({**row,"project":project,"repo":repo,"id":f"E{len(evidence)+1}"})
    return {"status":"retrieved" if evidence else "insufficient_evidence","scopes":status,"evidence":evidence,"automatic_external_transfer":False,"generation_performed":False,"note":"Current commit checks; scope-specific ranked results; no global score comparison or generation. Evidence is not executable."}
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--scope",action="append",nargs=2,required=True,metavar=("PROJECT","CHECKOUT"));p.add_argument("--semantic",action="store_true");a=p.parse_args(argv)
    import sys
    print(json.dumps(federate(a.scope,sys.stdin.read(351),a.semantic),indent=2))
if __name__=="__main__":main()
