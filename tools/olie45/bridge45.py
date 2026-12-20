"""Extend the deployed sync endpoint without changing the existing memory schema."""
from pathlib import Path
import time,os,json
BASE=Path(__file__).resolve().parent
def current(row):
    return (isinstance(row,dict) and set(row)=={'ok','time','musashi','arm','blit','dac','aros'}
        and row['ok'] is True and type(row['time'])==int and -120<=time.time()-row['time']<10800
        and [row[k] for k in ('musashi','arm','blit','dac','aros')]==[6400,1280,4096,4096,20])
def local():
    try:
        row=json.loads((BASE/'checks45.json').read_text())
        if current(row):
            return row
    except (OSError,ValueError):
        pass
    return {'ok':False}

if __name__=='__main__':
    p=BASE/'sync44.py'
    raw=p.read_bytes()
    s=raw.decode('utf-8-sig')
    for old,new in [('send(conn,dict(mac=local,digest=digest))','from bridge45 import local as checks45\n                    send(conn,dict(mac=local,digest=digest,checks=checks45()))'),
        ("        print('verified',digest)","        from bridge45 import current\n        row=reply.get('checks')\n        save('checks45.json',row if current(row) else {'ok':False})\n        print('verified',digest,current(row))")]:
        if s.count(old)!=1:
            raise ValueError('sync revision mismatch')
        s=s.replace(old,new)
    compile(s,str(p),'exec')
    with p.with_suffix('.before45').open('xb') as f:
        f.write(raw)
    tmp=p.with_suffix('.new')
    tmp.write_bytes(s.encode())
    if p.read_bytes()!=raw:
        raise ValueError('concurrent change')
    tmp.replace(p)
