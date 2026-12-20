"""Rotate paired local teachers. Judge only with trusted numeric tests."""
import json,time,sys,urllib.request,tempfile
from pathlib import Path
import functions43 as f
from guard import lock,gate
from oracle_priority import training_blocked
from interactive_guard import interactive_busy
BASE=Path(__file__).resolve().parent
L=BASE/'lab47'
MODELS=['qwen2.5-coder:7b-instruct-q4_K_M','gemma3:4b','deepseek-r1:8b','mistral:7b','llama3.1:8b','gpt-oss:20b','devstral:24b']
def save(name,data):
    p=L/name
    t=p.with_suffix('.tmp')
    t.write_text(json.dumps(data))
    t.replace(p)
def one(task,model,w,seed,previous):
    original=f.MODEL
    f.MODEL=model
    try:
        parts=f.propose(task,previous)
        code=f.function(task,parts)
        err=f.assess(w,task,parts,f.vectors(task,seed,False))
        if err:
            return dict(model=model,status='wrong',error=err,parts=parts)
        if f.assess(w,task,parts,f.vectors(task,seed+1,True)):
            return dict(model=model,status='quarantine')
        return dict(model=model,assisted=bool(previous),status='passed',parts=parts,code=code)
    except Exception as e:
        return dict(model=model,status='rejected',error=type(e).__name__)
    finally:
        f.MODEL=original

def hint(task):
    try:
        top=json.loads((L/'hits.json').read_bytes())[task][0]
        if top!=task:return ''
        p=L/(task+'-verified.json')
        if not p.exists():p=BASE.parent/'olie-specialist-c68k-arm64-v1/functions43'/(task+'.json')
        row=json.loads(p.read_bytes())
        if row['task']==task and f.function(task,row['parts'])==row['code']:
            return ' Previously tested expression structure: '+json.dumps(row['parts'])
    except (OSError,ValueError,TypeError,KeyError,IndexError):
        pass
    return ''
def work(report):
    with lock(f.ROOT/'xld/worker.lock'):
        if training_blocked(f.ROOT):
            return
        gate(f.ROOT,time.monotonic(),True)
        with urllib.request.urlopen('http://127.0.0.1:11435/api/tags',timeout=4) as r:
            available={m['name'] for m in json.load(r)['models']}
        models=[m for m in MODELS if m in available]
        if len(models)<2:raise ValueError('teachers')
        cursor=L/'teacher-cursor.json'
        n=json.loads(cursor.read_text()) if cursor.exists() else 0
        task=list(f.TASKS)[n%len(f.TASKS)]
        report.update(task=task,round=n)
        with tempfile.TemporaryDirectory(dir=L) as tmp:
            w=Path(tmp)
            f.snapshot(w)
            feedback=''
            for j in (0,1):
                if training_blocked(f.ROOT) or interactive_busy(f.ROOT):
                    break
                temp,free,_=gpu()
                if temp>=68 or free<3500:break
                row=one(task,models[(n+j)%len(models)],w,report['time'],feedback)
                report['results'].append(row)
                if row['status']=='wrong':
                    feedback='Repair this failed attempt '+json.dumps(row['parts'])+' using '+row['error']+hint(task)
                if row['status']=='passed':
                    save(task+'-verified.json',dict(task=task,source=row['model'],parts=row['parts'],code=row['code']))
            if report['results']:
                report['status']='complete' if len(report['results'])==2 else 'partial'
                save('teacher-cursor.json',n+1)
if __name__=='__main__':
    from guard import gpu
    row=dict(time=int(time.time()),status='deferred',results=[])
    try:
        if not (BASE/'PAUSE').exists() and not (f.OUT.parent/'PAUSE').exists():
            work(row)
    except (RuntimeError,OSError) as exc:
        row['reason']=str(exc)[:160]
    finally:
        save('teacher-status.json',row)
        with (L/'teachers.jsonl').open('a') as log:print(json.dumps(row),file=log)
        print(row)
