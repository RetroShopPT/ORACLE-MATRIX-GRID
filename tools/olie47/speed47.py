import urllib.request,json,time
for i in range(2):
    b=dict(model="ORACLE FUSION AUTO",stream=True,max_tokens=64,messages=[dict(role="user",content="Explica numa frase para que serve a memória RAM.")])
    t=time.monotonic()
    with urllib.request.urlopen('http://127.0.0.1:8767/v1/chat/completions',json.dumps(b).encode(),timeout=160) as r:
        first=None
        ans=''
        for line in r:
            if line.startswith(b'data: ') and b'[DONE]' not in line:
                part=json.loads(line[6:])['choices'][0]['delta'].get('content') or ''
                if part and not first:first=time.monotonic()-t
                ans+=part
        print(first,time.monotonic()-t,ans[:130],flush=True)
