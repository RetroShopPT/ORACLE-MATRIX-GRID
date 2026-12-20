"""One writer per side. Exchange only fixed-schema verified lessons via Tailscale."""
import json,os,socket,time,sys,tempfile,hashlib
from pathlib import Path
from projects44 import BASE,expected,project_rows,project_prompt

def save(name,value):
    tmp=BASE/(name+'.'+str(os.getpid()))
    tmp.write_text(json.dumps(value))
    tmp.replace(BASE/name)

def address():
    return json.loads((BASE/'peers44.json').read_text())

def mac_rows():
    import irq43
    with tempfile.TemporaryDirectory(dir=BASE) as t:
        result=irq43.main(Path(t))
    order=json.loads((BASE/'irq-memory.json').read_text())['order']
    if result['comparisons']!=576 or order!=[3,2,1,0]:
        raise ValueError('IRQ agreement required')
    return dict(swift=project_rows(),irq=order)

def win_rows():
    import functions43 as f
    seed=int(time.time())//86400
    lessons={'day':seed}
    with tempfile.TemporaryDirectory(dir=f.OUT) as t:
        w=Path(t)
        f.snapshot(w)
        for task in f.TASKS:
            entry=json.loads((f.OUT/(task+'.json')).read_text())
            rows=f.vectors(task,seed,False)[:12]
            if f.assess(w,task,entry['parts'],rows):
                raise ValueError('failed '+task)
            lessons[task]=rows
    return json.loads(json.dumps(lessons))

def checked(value,mac):
    if mac:
        if value!=dict(swift=expected(),irq=[3,2,1,0]):
            raise ValueError('invalid Mac lessons')
        data=value['swift']+value['irq']
    else:
        if set(value)!={'clock','endian','rotate','day'} or type(value['day'])!=int or not 1<=value['day']<=100000:
            raise ValueError('tasks')
        data=[]
        import random
        for task,rows in value.items():
            if task=='day':
                continue
            rng=random.Random(value['day'])
            if len(rows)!=12:
                raise ValueError('size')
            for i,row in enumerate(rows):
                x,y=rng.getrandbits(32),rng.getrandbits(32)
                if i<6:
                    x=[0,1,255,256,65535,4294967295][i]
                    y=0 if i%2 else 4294967295
                n=rng.randrange(1,13)
                if task=='clock':
                    n=1<<(n%3)
                    v=4*x//n+4*y
                elif task=='rotate':
                    v=((x%65536)*2**n)%65536+(x%65536)//2**(16-n)
                else:
                    v=256*(x%256)+x//256%256
                if row!=[x,y,n,v]:
                    raise ValueError('counterexample')
                data.extend(row)
    if any(type(x)!=int for x in data):
        raise ValueError('type')
    return value

def recv(s):
    with s.makefile('rb') as f:
        line=f.readline(8192)
        if not line.endswith(b'\n'):
            raise ValueError('frame')
        return json.loads(line)

def send(s,data):
    s.sendall(json.dumps(data).encode()+b'\n')

def merge(mac,win):
    doc=dict(mac=checked(mac,True),windows=checked(win,False))
    digest=hashlib.sha256(json.dumps(doc,sort_keys=True).encode()).hexdigest()
    save('memory44.json',doc)
    save('sync44-status.json',dict(time=time.time(),digest=digest,status='verified'))
    return digest

def serve():
    a=address()
    with socket.socket() as listener:
        listener.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
        listener.bind((a['mac'],a['port']))
        listener.listen(2)
        listener.settimeout(30)
        refreshed=0
        while True:
            try:
                if (BASE/'PAUSE').exists():
                    time.sleep(30)
                    continue
                if time.monotonic()-refreshed>3600 or not refreshed:
                    local=checked(mac_rows(),True)
                    refreshed=time.monotonic()
                conn,peer=listener.accept()
                with conn:
                    if peer[0]!=a['windows']:
                        continue
                    conn.settimeout(8)
                    remote=checked(recv(conn),False)
                    digest=merge(local,remote)
                    send(conn,dict(mac=local,digest=digest))
            except socket.timeout:
                continue
            except Exception as e:
                save('sync44-error.json',dict(time=time.time(),error=str(e)[:160]))
                time.sleep(10)

def client():
    a=address()
    if (BASE/'PAUSE').exists() or (BASE.parent/'olie-specialist-c68k-arm64-v1/PAUSE').exists():
        return
    local=checked(win_rows(),False)
    with socket.create_connection((a['mac'],a['port']),timeout=15,source_address=(a['windows'],0)) as s:
        send(s,local)
        reply=recv(s)
        digest=merge(reply['mac'],local)
        if digest!=reply['digest']:
            raise ValueError('digest disagreement')
        print('verified',digest)

if __name__=='__main__':
    if os.name=='nt':
        for attempt in range(3):
            try:
                client()
                break
            except Exception as e:
                save('sync44-error.json',dict(time=time.time(),attempt=attempt+1,error=str(e)[:400]))
                if attempt==2:
                    raise
                time.sleep(8)
    else:
        serve()
