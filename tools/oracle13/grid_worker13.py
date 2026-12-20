import fcntl,sys,time,json,threading,subprocess,re
from pathlib import Path
import grid_checks13 as checks
ROOT=Path.home()/'Developer/XTREME-Development-Orchestrator'
sys.path.insert(0,str(ROOT))
LOCK=threading.Lock()
TOPICS=('M68K','NEO68K','68000','ARM64','AARCH64','VERILOG','FPGA','NEON','BLITTER','AGNUS','CCR')
def review(i):
    import urllib.request
    model=ROOT/'state/olie/models/Qwen2.5-Coder-1.5B-Instruct-4bit'
    q='List two concrete boundary tests for '+TOPICS[i]+'. Maximum 40 words.'
    body=dict(model=str(model),messages=[dict(role='user',content=q)],temperature=0,stream=False,max_tokens=96)
    req=urllib.request.Request('http://127.0.0.1:8081/v1/chat/completions',json.dumps(body).encode(),{'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=18) as r:
        row=json.load(r)['choices'][0]
        if row.get('finish_reason')!='stop':return dict(state='incomplete')
        return dict(state='suggestion',checks=row['message']['content'][:650],verified=False)
def handle(h):
    if (checks.D/'GRID13_OFF').exists():return h.send_json(dict(state='disabled'),503)
    try:
        n=int(h.headers.get('Content-Length',0))
        if not 0<n<=192:raise ValueError()
        msg=json.loads(h.rfile.read(n))
        if set(msg)!={'job','kind','part','protocol'} or msg['protocol']!=13 or not re.fullmatch('[a-f0-9]{32}',msg['job']):raise ValueError()
        if msg['kind'] not in (*checks.KINDS,'review','rescue_ccr','rescue_agnus','native') or type(msg['part'])!=int or msg['part'] not in range(len(TOPICS) if msg['kind']=='review' else 4):raise ValueError()
    except (ValueError,TypeError,KeyError):return h.send_json(dict(state='invalid'),400)
    if not LOCK.acquire(False):return h.send_json(dict(state='busy'),409)
    try:
        from mobile13 import admission,power_policy
        state=power_policy(msg['kind'] in (*checks.KINDS,'review'))
        if state!='ready':return h.send_json(dict(state=state,protocol=13,job=msg['job']))
        import olie
        with (ROOT/'state/worker.lock').open('r+') as f:
            fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
            gate=olie.guardian(False)
            state=admission(gate)
            if state!='ready':return h.send_json(dict(state=state,protocol=13,job=msg['job']))
            if msg['kind']=='review':
                return h.send_json(dict(review(msg['part']),protocol=13,job=msg['job']))
            if msg['kind']=='native':
                import platform
                r=json.loads((checks.LAB/'report46.json').read_bytes())
                good=(platform.machine()=='arm64' and r.get('platform')=='native' and r.get('sha')==checks.REV and r.get('ok') is True and 0<=time.time()-r['time']<86400)
                return h.send_json(dict(state='native_report' if good else 'unverified',protocol=13,job=msg['job'],timestamp=r['time'],comparisons=r['comparisons']))
            data=checks.run(msg['kind'].removeprefix('rescue_'),msg['part'])
            return h.send_json(dict(data,state='done',job=msg['job']))
    except Exception:return h.send_json(dict(state='unavailable'),503)
    finally:LOCK.release()
