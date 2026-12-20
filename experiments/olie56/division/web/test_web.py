import json,sys,threading,urllib.request,time,statistics,hashlib,sqlite3
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from patch_web import HERE,ROOT,GATEWAY,BACKUP,candidate
sys.path.insert(0,str(GATEWAY.parent))
sys.path.insert(0,str(HERE))
import oracle_auto_gateway as live
import morpheus_div_web as shared
shared.MODULE=Path(sys.argv[1]).resolve() if len(sys.argv)==2 else ROOT/'oracle-fusion/oracle_routing_v1/olie_div.py'
shared.POLICY=HERE/'olie-div-web-policy.sha256'
with sqlite3.connect((ROOT/'open-webui/data/webui.db').as_uri()+'?mode=ro',uri=True) as db:
    policy=json.loads(db.execute('select params from model where id=?',('ORACLE FUSION AUTO',)).fetchone()[0])['system']
assert hashlib.sha256(policy.strip().encode('utf8')).hexdigest()==shared.POLICY.read_text('utf-8-sig').strip()
old=GATEWAY.read_bytes()
if b'morpheus_div_web' in old:
    original=BACKUP.read_bytes()
    if old!=candidate(original):raise ValueError('unexpected installed version')
    old=original
ns=dict(vars(live))
exec(compile(candidate(old),str(GATEWAY),'exec'),ns)
ns['MODE']='windows'
q='No 68000, como ficam as flags do CCR em caso de overflow na DIVU.W?'
def fail(*a,**k):raise AssertionError('unexpected inference call')
ns['req']=fail
ns['context']=fail
ns['web_answer']=fail
ns['local_answer']=fail
ns['identity']=fail
ns['OWNER']=''
# Test routing without serving or calling models for negatives.
body=dict(model=ns['AUTO'],messages=[dict(role='user',content=q)],max_tokens=256)
answer=ns['route'](body,q,256)
assert answer[1:] == ('verified-knowledge','stop')
assert all(s in answer[0] for s in ('V=1 e C=0','N e Z ficam indefinidos','X mantém'))
from morpheus_div_web import checked_word_division,_load,approved_messages
assert approved_messages([dict(role='system',content=policy),*body['messages']])
assert not approved_messages([dict(role='system',content='Answer in JSON.'),*body['messages']])
assert not approved_messages([*body['messages'],dict(role='assistant',content='reply'),*body['messages']])
assert 'exceção 5' in checked_word_division('68000 DIVU.W src=0 dst=42')
zero='68000 DIVS.W src=0 dst=42'
assert 'exceção 5' in ns['route'](dict(body,messages=[dict(role='user',content=zero)]),zero,256)[0]
assert checked_word_division('68000 DIVU.W src=65536 dst=42') is None
assert checked_word_division('68020 DIVS.W src=1 dst=3') is None
assert checked_word_division('M68K DIVS.W src=0xFFFD dst=7').find('DST=0x0001FFFE')>=0
with patch.object(_load(),'OFF',HERE):
    assert checked_word_division(q) is None
server=ThreadingHTTPServer(('127.0.0.1',0),ns['Handler'])
ns['PORT']=server.server_port
thread=threading.Thread(target=server.serve_forever,daemon=True)
thread.start()
ttft=[]; total=[]
try:
    for stream in (False,True):
        for i in range(15):
            prompt=q if i<11 else ("68000 DIVU.W src=0 dst=42" if i<13 else zero)
            body['stream']=stream
            body['messages']=[dict(role='system',content=policy),dict(role='user',content=prompt)] if i%2 else [dict(role='user',content=prompt)]
            req=urllib.request.Request('http://127.0.0.1:'+str(server.server_port)+'/v1/chat/completions',
                json.dumps(body).encode(),{'Content-Type':'application/json'})
            t=time.perf_counter()
            with urllib.request.urlopen(req,timeout=10) as r:
                if not stream:
                    ans=json.load(r)['choices'][0]['message']['content']
                else:
                    chunks=[];done=False;first=None
                    for line in r:
                        if line.strip()==b'data: [DONE]':done=True;break
                        if line.startswith(b'data: '):
                            content=json.loads(line[6:])['choices'][0]['delta'].get('content','')
                            if content and first is None:first=time.perf_counter()-t
                            chunks.append(content)
                    ans=''.join(chunks)
                    assert done and first is not None
                    if 0<i<11:ttft.append(first)
            expected=('V=1 e C=0','N e Z ficam indefinidos','X mantém') if i<11 else ('exceção 5','Não há quociente')
            assert all(x in ans for x in expected),ans
            if stream and 0<i<11:total.append(time.perf_counter()-t)
    report=dict(before_sha256=hashlib.sha256(old).hexdigest(),
                after_sha256=hashlib.sha256(candidate(old)).hexdigest(),
                policy_sha256=hashlib.sha256(shared.POLICY.read_bytes()).hexdigest(),
                wrapper_sha256=hashlib.sha256((HERE/'morpheus_div_web.py').read_bytes()).hexdigest(),
                full_requests=22,zero_requests=8,ttft_median=statistics.median(ttft),total_median=statistics.median(total),
                local_only=True)
    (HERE/'web-test.json').write_text(json.dumps(report),encoding='utf8')
    print(json.dumps(report))
finally:
    server.shutdown()
    server.server_close()
