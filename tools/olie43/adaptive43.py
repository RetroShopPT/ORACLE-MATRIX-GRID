"""Local feedback controller. Only development counterexamples enter replay."""
import json,re,shutil,time
from pathlib import Path

def history(out):
    p=out/'history.jsonl'
    if p.exists():
        with p.open() as f:
            for line in f:
                try:
                    row=json.loads(line)
                    if isinstance(row,dict) and row.get('status') in ('verified','failed','quarantine'):
                        yield row
                except ValueError:
                    continue

def choose(out,tasks,index):
    # Every second slot is round robin. Extra slots target recent weak tasks.
    default=tasks[(index//2)%len(tasks)]
    if index%2==0:
        return default
    rows=list(history(out))[-24:]
    def score(task):
        recent=[r for r in rows if r.get('task')==task][-3:]
        return sum(3 if r['status']!='verified' else 0 if r.get('first_pass') else 1 for r in recent)
    choices=[t for t in tasks if not rows or t!=rows[-1].get('task')]
    return max(choices,key=score) if choices else default

def replay(out,task):
    cases={}
    for row in list(history(out))[-60:]:
        if row.get('task')!=task:
            continue
        for _,failure in row.get('attempts',[]):
            m=re.fullmatch(r'x=(\d+), y=(\d+), n=(\d+): expected \d+, got \d+',failure)
            if not m:
                continue
            x,y,n=map(int,m.groups())
            if max(x,y)>=2**32 or not 1<=n<=12:
                continue
            if task=='clock':
                if n not in (1,2,4):
                    continue
                want=4*x//n+4*y
            elif task=='rotate':
                v=x%65536
                want=(v*2**n)%65536+v//2**(16-n)
            elif task=='endian':
                want=(x%256)*256+(x//256)%256
            else:
                continue
            cases[x,y,n]=(x,y,n,want)
    return list(cases.values())[-16:]

def backup(p):
    if p.exists():
        shutil.copyfile(p,p.with_suffix('.previous'))

def recall(p,validate):
    for path in (p,p.with_suffix('.previous')):
        if path.exists():
            try:
                data=json.loads(path.read_text())
                validate(data)
                return data
            except (ValueError,TypeError,SyntaxError,KeyError,AttributeError):
                path.rename(path.with_suffix('.invalid-'+str(time.time_ns())))
    return None

def irq_order(train):
    from itertools import permutations
    valid=[order for order in permutations(range(4)) if all(
        sum(row[19+j]<<(8*i) for i,j in enumerate(order))==row[4] for row in train)]
    if len(valid)!=1:
        raise ValueError('ambiguous byte order')
    return list(valid[0])
