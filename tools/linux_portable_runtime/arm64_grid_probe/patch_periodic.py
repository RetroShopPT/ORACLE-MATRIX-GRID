from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text(encoding="utf-8")
old='    return {"status":"review_only","slot":slot,"jobs":results,'
new='''    # Fixed daily regression only: do not confuse replay with new learning.
    # No extra scheduler; use the existing coordinator and authenticated readiness.
    if "linux-01" in enrolled:
        kind="arm64_block47_probe"
        request=hashlib.sha256(f"grid-arm64-block47-v1:{now//86400}".encode()).hexdigest()[:32]
        result=enqueue_auto(c,request,kind,{"linux-01"},now,one_pending_kind=True,queue_reserve=RESERVE)
        results.append({"kind":kind,**result})
    return {"status":"review_only","slot":slot,"jobs":results,'''
if s.count(old)!=1:raise RuntimeError("periodic patch mismatch")
s=s.replace(old,new)
compile(s,str(p),"exec");p.write_text(s,encoding="utf-8",newline="\n")
