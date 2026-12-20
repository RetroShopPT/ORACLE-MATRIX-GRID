import time,json,urllib.request
for q in ['Explica numa frase para que serve a memória RAM.','O que é uma FPGA?','Explica numa frase para que serve a memória RAM.']:
    b=dict(model='gemma3:4b',stream=True,keep_alive='10m',options=dict(num_gpu=0,num_thread=4,num_ctx=2048,temperature=0.1,num_predict=96),messages=[dict(role='system',content='Responde em português de Portugal. Usa uma frase curta e precisa.'),dict(role='user',content=q)])
    t=time.monotonic()
    ans=''
    with urllib.request.urlopen('http://127.0.0.1:11440/api/chat',json.dumps(b).encode(),timeout=90) as r:
        for line in r:
            row=json.loads(line)
            if not ans:first=time.monotonic()-t
            ans+=row['message']['content']
    print(first,time.monotonic()-t,ans,flush=True)
