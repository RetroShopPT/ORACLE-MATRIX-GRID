"""Build the specialist worker candidate without changing score or gates."""
from pathlib import Path
import sys

IMPORT="from curriculum import flags,compare,batch_fingerprint"
EVAL='                res[s]=flags(b[s],outputs)'
REPORT='    record(dest,"guardar_resultados",started=start)'

def candidate(source):
    changes=[
        (IMPORT,IMPORT+"\nfrom curriculum import parse_answer\nfrom output_diagnostics import diagnose"),
        (EVAL,EVAL+'\n                res[s]["output_diagnostics"]=diagnose(b[s],outputs,res[s],parse_answer)'),
        (REPORT,'    report["output_diagnostics"]={phase:{split:values["output_diagnostics"] for split,values in result.items()} for phase,result in (("before",before),("after",after))}\n'+REPORT)]
    for old,new in changes:
        if source.count(old)!=1:
            raise ValueError("worker drift")
        source=source.replace(old,new)
    compile(source,"specialist_worker_v1.py","exec")
    return source

if __name__=="__main__":
    src,dest=map(Path,sys.argv[1:])
    if dest.exists():
        raise FileExistsError(dest)
    dest.write_text(candidate(src.read_text("utf-8-sig")),encoding="utf-8")
