"""MATRIX GRID 1.3. Idempotent validation shards only. No shell dispatch."""
import json,re,time,sys,uuid,sqlite3,threading,queue,os
from contextlib import closing
from pathlib import Path
import grid_checks13 as checks
D=Path(__file__).resolve().parent
ROOT=D.parents[1]
sys.path.insert(0,str(ROOT/'research-v4'))
DB=D/'oracle13.sqlite3'
def db():
    c=sqlite3.connect(DB,timeout=1,isolation_level=None)
    c.execute('CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,stamp INTEGER,summary TEXT)')
    c.execute('CREATE TABLE IF NOT EXISTS cooldown(node TEXT PRIMARY KEY,until INTEGER,reason TEXT)')
    return c
def registry(mac):
    nodes={'macbook-pro-m1':(mac,checks.KINDS)}
    p=D/'nodes13.json'
    if p.exists():
        entries=json.loads(p.read_bytes())
        if not isinstance(entries,list) or len(entries)>7:raise ValueError('registry')
        for row in entries:
            if row.get('enabled') is not True:continue
            name=row['name']
            if not re.fullmatch('[a-z][a-z0-9-]{0,40}',name) or name in nodes or name=='windows-01':raise ValueError('node')
            kinds=row['kinds']
            if not kinds or not set(kinds)<=set(checks.KINDS):raise ValueError('capability')
            nodes[name]=('https://'+name+'.'+mac.split('.',1)[1],kinds)
    return nodes
def exchange(http,url,job,kind,part,rescue=False):
    r=http(url+'/v1/grid13',dict(protocol=13,job=job,kind=('rescue_'+kind if rescue else kind),part=part),timeout=3)
    if r['job']!=job or r['protocol']!=13:raise ValueError('receipt')
    if r['state'] in ('mobile_deferred','resource_deferred','windows_preferred'):return r
    count=768 if kind=='ccr' else 1024
    if (r['state']!='done' or r['kind']!=kind or r['part']!=part or r['count']!=count
        or type(r['failed'])!=int or not 0<=r['failed']<=count):raise ValueError('result')
    return r
def batch(kind,http,nodes,local=checks.run,limit=2.5):
    if kind not in checks.KINDS:raise ValueError('kind')
    job=uuid.uuid4().hex
    start=time.monotonic()
    now=int(time.time())
    with closing(db()) as c:
        skip=dict(c.execute('SELECT node,reason FROM cooldown WHERE until>?',(now,)))
        live=[k for k in nodes if k not in skip and kind in nodes[k][1]]
        # Two Windows shards first by policy. Rotate the remaining two across peers.
        if live:
            i=(now//300)%len(live)
            live=(live[i:]+live[:i])[:2]
        pending={}
        inbox=queue.Queue()
        def remote(name,part):
            try:r=exchange(http,nodes[name][0],job,kind,part)
            except Exception:r={'state':'unavailable'}
            inbox.put((name,part,r))
        for part,name in enumerate(live,2):
            pending[part]=name
            threading.Thread(target=remote,args=(name,part),daemon=True).start()
        results={}
        states={k:'cooldown:'+v for k,v in skip.items() if k in nodes}
        def here(part):
            try:results[part]=dict(local(kind,part),node='windows-01')
            except (OSError,ValueError,ImportError):
                for name,(url,kinds) in nodes.items():
                    if kind not in kinds or states.get(name) in ('timeout','unavailable'):continue
                    try:r=exchange(http,url,job,kind,part,rescue=True)
                    except Exception:continue
                    if r['state']=='done':
                        results[part]=dict(r,node=name)
                        states[name]='rescue'
                        return
                raise
        for part in range(4):
            if part not in pending:here(part)
        while pending:
            try:name,part,r=inbox.get(timeout=max(0,start+limit-time.monotonic()))
            except queue.Empty:break
            del pending[part]
            states[name]=r['state']
            if r['state']=='done':results[part]=dict(r,node=name)
            else:here(part)
        for part,name in pending.items():
            states[name]='timeout'
            here(part)
        for name,state in states.items():
            if state.startswith('cooldown:'):continue
            if state!='done':
                c.execute('INSERT OR REPLACE INTO cooldown VALUES(?,?,?)',(name,now+(300 if state in ('mobile_deferred','windows_preferred') else 60),state))
        summary=dict(job=job,kind=kind,states=states,parts=[results[i]['node'] for i in range(4)],
                     count=sum(x['count'] for x in results.values()),failed=sum(x['failed'] for x in results.values()),
                     ms=round((time.monotonic()-start)*1000))
        c.execute('INSERT INTO jobs VALUES(?,?,?)',(job,now,json.dumps(summary)))
        c.execute('DELETE FROM jobs WHERE stamp<?',(now-7*86400,))
        return summary
def status():
    with closing(db()) as c:
        return [dict(json.loads(s),time=t) for t,s in c.execute('SELECT stamp,summary FROM jobs ORDER BY rowid DESC LIMIT 4')]
def schedule(kind):
    import oracle_auto_gateway as gw
    if any((p/'PAUSE').exists() for p in (ROOT/'olie-technical-v21',ROOT/'olie-specialist-c68k-arm64-v1')) or (D/'GRID13_OFF').exists():return dict(state='paused')
    try:nodes=registry(gw.MAC)
    except (OSError,ValueError,TypeError,KeyError,AttributeError):nodes={}
    if (ROOT/'research-v4/PEER_OFF').exists():nodes={}
    return batch(kind,gw.req,nodes)
if __name__=='__main__':
    for kind in checks.KINDS:
        row=schedule(kind)
        print(json.dumps(row),flush=True)
        if row.get('failed'):sys.exit(1)
