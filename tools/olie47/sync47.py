"""Light recovery polling after sleep. Only persist a fully verified reply."""
from pathlib import Path
import time,os,json,hashlib,socket
import sync44 as prev
from bridge45 import current
BASE=prev.BASE
def exchange():
    a=prev.address()
    if (BASE/'PAUSE').exists() or (BASE.parent/'olie-specialist-c68k-arm64-v1/PAUSE').exists():
        return
    local=prev.checked(prev.win_rows(),False)
    with socket.create_connection((a['mac'],a['port']),timeout=15,source_address=(a['windows'],0)) as s:
        s.settimeout(35)
        prev.send(s,local)
        reply=prev.recv(s)
    mac=prev.checked(reply['mac'],True)
    expected=hashlib.sha256(json.dumps(dict(mac=mac,windows=local),sort_keys=True).encode()).hexdigest()
    if reply['digest']!=expected:
        raise ValueError('digest disagreement')
    prev.merge(mac,local)
    row=reply.get('checks')
    prev.save('checks45.json',row if current(row) else {'ok':False})
    prev.save('health47.json',dict(time=time.time(),state='verified',digest=expected))
    print('verified',expected)
def tick():
    try:
        last=json.loads((BASE/'health47.json').read_text())
        if last['state']=='verified' and 0<=time.time()-last['time']<720:
            return
    except (OSError,ValueError,KeyError):
        pass
    try:
        exchange()
    except Exception as e:
        prev.save('health47.json',dict(time=time.time(),state='retry_next_tick',error=type(e).__name__))
        raise
if __name__=='__main__':
    tick()
