from pathlib import Path
import shutil
root = Path.cwd()
d = root/'oracle-fusion/oracle_routing_v1'
f = root/'continuous-specialist/xld_continuous.py'
b = d/'bridge.py'
def stage(p, old, new):
    s = p.read_text('utf8')
    assert s.count(old)==1 and 'olie51' not in s.lower()
    s = s.replace(old,new)
    compile(s,str(p),'exec')
    assert not p.with_suffix('.pre51').exists()
    shutil.copy2(p,p.with_suffix('.pre51'))
    p.with_suffix('.stage').write_text(s,'utf8')
stage(f,'    for _ in range(8):',"""    if task in EXPANDED_TASKS and not (__import__('pathlib').Path(__file__).parent/'OLIE51_OFF').exists():
        # Exact midpoint between adjacent integer classes in normalized space.
        half = 0.5 / ((1 << int(task[-2:])) - 1)
        candidate = [1., 1., -1.-half] if task.startswith('carry') else [-1., 1., -half]
        b,v=score(w,va),score(candidate,va)
        bt,vt=score(w,te),score(candidate,te)
        n = (1 << int(task[-2:])) - 1
        edges = [((a/n,b0/n,1.),int(a+b0>n if task.startswith('carry') else a<b0))
                 for a in (0,1,n//2,n-1,n) for b0 in (0,1,n//2,n//2+1,n-1,n)]
        before, after = score(w,edges), score(candidate,edges)
        accept = v == vt == len(te) and after==len(edges) and (v>b or after>before)
        return candidate,dict(validation_before=b, validation_after=v, audit_before=bt,
            audit_after=vt, total=len(te), training_samples=0, elapsed_ms=round((time.monotonic()-start)*1000),
            accepted_experimental=accept, production_promoted=False, method='analytic51', edges_before=before, edges_after=after,
            audit_only=(list(w)==candidate))
    for _ in range(8):""")
stage(b,'        return run(http,endpoint,question,budget,route)',"""        from .olie51 import route as checked
        return checked(question, lambda: run(http,endpoint,question,budget,route))""")
for p in (f,b):
    p.with_suffix('.stage').replace(p)

from pathlib import Path
p=Path('continuous-specialist/xld_continuous.py')
s=p.read_text('utf8')
old='                if check(root):raise RuntimeError("resource gate changed")'
assert s.count(old)==1
s=s.replace(old,'''                if check(root):
                    with c:c.execute("UPDATE settings SET last_status='resource_deferred' WHERE id=1")
                    return {"status":"resource_deferred"}''').replace('else "no_improvement"','else ("audit_only" if report.get("audit_only") else "no_improvement")')
compile(s,str(p),'exec')
p.with_suffix('.stage').write_text(s,'utf8')
p.with_suffix('.stage').replace(p)
