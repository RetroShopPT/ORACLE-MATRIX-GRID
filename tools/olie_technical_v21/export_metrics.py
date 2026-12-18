"""Export bounded local aggregate reports for manual ORACLE Studio import."""
import argparse,hashlib,json,pathlib
from curriculum import DOMAINS
from guard import REV
def export(root):
    out=[]
    for p in sorted((root/"olie-technical-v21"/"runs").glob("????-??-??/report.json"))[-30:]:
        try:
            if p.is_symlink() or p.stat().st_size>64000:continue
            raw=p.read_bytes();r=json.loads(raw);v=r["scores"]["test"];d=r["domain"]
            if d not in DOMAINS or r["revision"]!=REV or r["promoted"] is not False:continue
            b,a,n=(v[k] for k in ("baseline","candidate","total"))
            if any(type(x) is not int for x in (b,a,n)) or n!=16 or not (0<=b<=n and 0<=a<=n):continue
            out.append(dict(schema=1,node="WINDOWS-01",observed_at=r["observed_at"],quality=[dict(metric="olie-v21-"+d,kind="llm_accuracy",baseline=b,candidate=a,total=n,sha256=hashlib.sha256(raw).hexdigest())]))
        except (OSError,ValueError,TypeError,KeyError):continue
    return out
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--root",type=pathlib.Path,required=True);a=p.parse_args()
    print(json.dumps(export(a.root.resolve()),sort_keys=True))
