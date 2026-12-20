"""Preserve original MLX provider. Bind AUTO to the Windows loopback only."""
import json,sqlite3,time,urllib.request,sys,ipaddress,urllib.parse
from pathlib import Path
db=Path(__file__).resolve().parents[1]/'open-webui/data/webui.db'
win='http://127.0.0.1:8767/v1'
def models(url):
    with urllib.request.urlopen(url+'/models',timeout=6) as r:
        return [s['id'] for s in json.load(r)['data']]
auto='ORACLE FUSION AUTO'
if not db.is_file() or models(win)!=[auto]:raise RuntimeError('gateway')
with sqlite3.connect(db,timeout=4) as c:
    keys=['openai.api_base_urls','openai.api_keys','openai.api_configs']
    def read():
        return [json.loads(c.execute('select value from config where key=?',(k,)).fetchone()[0]) for k in keys]
    before=read()
    urls,secrets,config=before
    mac=urls[0]
    u=urllib.parse.urlparse(mac)
    if ipaddress.ip_address(u.hostname) not in ipaddress.ip_network('100.64.0.0/10') or u.port!=8082:raise ValueError('provider')
    mlx=['MLX-Qwen2.5-Coder-0.5B-Instruct-4bit','MLX-Qwen2.5-Coder-1.5B-Instruct-4bit','MLX-Qwen3-0.6B-4bit']
    old=[[mac],secrets[:1],{}]
    new=[[mac,win],secrets[:1]+[''],{'0':dict(enable=True,connection_type='local',model_ids=mlx),'1':dict(enable=True,connection_type='local',model_ids=[auto])}]
    if '--rollback' in sys.argv:old,new=new,old
    elif set(models(mac))!=set(mlx+[auto]):raise ValueError('unexpected MLX list')
    c.execute('begin immediate')
    if read()!=old:raise ValueError('configuration changed')
    for k,v in zip(keys,new):
        c.execute('update config set value=?,updated_at=? where key=?',(json.dumps(v),int(time.time()),k))
    if read()!=new:raise ValueError('verification')
print('verified provider mapping',len(new[0]))
