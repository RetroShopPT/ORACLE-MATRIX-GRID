"""Paired offline classification smoke test. Never feed results into training."""
import csv,io,time,sys,urllib.request,statistics
from sources51 import L,json,tarfile,hashlib
def cases():
    for name,h in [('amalia.json','ef52b27a824968be5e8a0a57d02ea7a5ff1093eeee6050d435b795af96a64aeb'),('glue.tar.gz','64e0750f2b7ecfb20c42d8e6f48798dfa45039b1f887521cc9878a9c36a1b7c8')]:
        if hashlib.sha256((L/name).read_bytes()).hexdigest()!=h:raise ValueError(name)
    data=json.loads((L/'amalia.json').read_bytes())
    for i in range(4):
        rows=[x for x in data if x['answer']==i and not x['is_completion'] and x['subject']=='Philosophy']
        x=min(rows,key=lambda x:len(x['question'])+sum(map(len,x['choices'])))
        yield 'exam',x['question']+'\n'+'\n'.join(c+' '+v for c,v in zip('ABCD',x['choices'])),'ABCD'[i],'ABCD'
    with tarfile.open(L/'glue.tar.gz') as t:
        r=list(csv.DictReader(io.TextIOWrapper(t.extractfile('glue_data_ptpt/RTE/dev.tsv'),encoding='utf8'),delimiter='\t'))
    for i,label in enumerate(['entailment','not_entailment']):
        for x in sorted([x for x in r if x['label']==label],key=lambda x:len(str(x)))[:2]:
            yield 'rte','Texto: '+x['sentence1']+'\nConclui-se que '+x['sentence2']+'? A Sim B Não','AB'[i],'AB'
def call(body):
    req=urllib.request.Request('http://127.0.0.1:11441/api/chat',json.dumps(body).encode(),{'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=100) as r:return json.load(r)
def run(model):
    rows=[]
    for group,q,y,letters in cases():
        body=dict(model=model,stream=False,keep_alive='10m',options=dict(num_gpu=0,num_thread=4,num_ctx=2048,temperature=0,num_predict=6),messages=[dict(role='user',content=q+'\nResponde só com a letra correta.')],format={'type':'string','enum':list(letters)})
        if model.startswith('qwen'):body['think']=False
        a=call(body)
        guess=json.loads(a['message']['content'])
        rows.append(dict(group=group,correct=guess==y,seconds=round(a['total_duration']/1e9,3),load=round(a['load_duration']/1e9,3)))
        print(group,rows[-1],flush=True)
    (L/(model.replace(':','-')+'.json')).write_text(json.dumps(rows))
    print(sum(x['correct'] for x in rows),statistics.median(x['seconds'] for x in rows))
if __name__=='__main__':run(sys.argv[1])
