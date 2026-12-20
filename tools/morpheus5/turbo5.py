import json,re,time,uuid,urllib.request
import fusion_v11 as f
import grid_local_models as grid
import threading
busy=threading.Lock()
def ready():
    try:
        if (grid.ram_free_gib() or 0)<8:return False
        return any(m['name']=='gemma3:4b' and m['size_vram']==0 for m in f.http(11440,'/api/ps',timeout=1)['models'])
    except (OSError,ValueError,KeyError):return False
def eligible(q,msgs,role):
    return role in ('general','knowledge') and len(q)<350 and sum(len(m['content']) for m in msgs)<950 and not re.search(r'(?i)oracle|olie|morpheus|proje[ct]|github|ficheiro|document|anexo|encomenda|pessoal|hoje|agora|atual|últim|mister|68k|aros|https?:|<source|<context',str(msgs[1:]))
def stream(handler,b,msgs,n,role,started,repetitive):
    cid='chatcmpl-'+uuid.uuid4().hex
    sent=lost=False
    stamp=int(time.time())
    def send(text,finish=None):
        nonlocal sent,lost
        if lost:return
        try:
            delta={'content':text} if text else {}
            if not sent:
                handler.send_response(200)
                handler.send_header('Content-Type','text/event-stream')
                handler.send_header('Cache-Control','no-store')
                handler.send_header('X-Accel-Buffering','no')
                handler.end_headers()
                delta['role']='assistant'
                sent=True
            obj=dict(id=cid,object='chat.completion.chunk',model=b['model'],created=stamp,choices=[dict(index=0,delta=delta,finish_reason=finish)])
            handler.wfile.write(('data: '+json.dumps(obj)+'\n\n').encode())
            if finish:handler.wfile.write(b'data: [DONE]\n\n')
            handler.wfile.flush()
        except OSError:lost=True
    def execute(timeout):
        body=dict(model='gemma3:4b',messages=msgs,stream=True,keep_alive='20m',options=dict(num_gpu=0,num_thread=4,num_ctx=2048,num_predict=n,temperature=0.2))
        req=urllib.request.Request('http://127.0.0.1:11440/api/chat',json.dumps(body).encode(),{'Content-Type':'application/json'})
        text=''
        finish='length'
        bad=False
        with urllib.request.urlopen(req,timeout=timeout) as response:
            for line in response:
                row=json.loads(line)
                if 'error' in row:break
                part=row.get('message',{}).get('content','')
                if part and not bad:
                    text+=part
                    if len(text)>120 and repetitive(text):bad=True
                    else:send(part)
                if row.get('done'):
                    if not bad and row.get('done_reason')=='stop':finish='stop'
                    break
        return finish
    if not ready() or not busy.acquire(False):return False
    try:
        reason=execute(45)
    except (OSError,ValueError,RuntimeError):
        if not sent:return False
        reason='length'
    finally:busy.release()
    if not sent:return False
    send('',reason)
    print(json.dumps(dict(route='windows-turbo',role=role,seconds=round(time.monotonic()-started,3),finish_reason=reason)),flush=True)
    return True
