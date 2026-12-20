from pathlib import Path
import hashlib,os
import adaptive43
base=Path(__file__).resolve().parent
windows=os.name=='nt'
p=base/('functions43.py' if windows else 'irq43.py')
pin='89982bd16427fd408e99424154e291218aa77bd3a51f1b81f36a1da46e01ce75' if windows else '3e19afa3117769e4ec80ac2a2373842d6582d592a3afd0580b408df5dd128e6f'
raw=p.read_bytes()
if hashlib.sha256(raw).hexdigest()!=pin:
    raise ValueError('revision mismatch')
s='import adaptive43 as ctrl\n'+raw.decode('utf-8-sig').replace('\r\n','\n')
def edit(a,b):
    global s
    if s.count(a)!=1:
        raise ValueError(a)
    s=s.replace(a,b)
if windows:
    edit("old=json.loads(memory.read_text()) if memory.exists() else None","old=ctrl.recall(memory,lambda data:function(task,data['parts']))")
    edit("train=vectors(task,seed,False)","extra=ctrl.replay(OUT,task)\n    train=vectors(task,seed,False)+extra")
    edit("    if old:\n        feedback='Previously verified example: '+json.dumps(old['parts'])","    assisted=False")
    edit("                parts=propose(task,feedback)", """                if source=='qwen-repair' and old:
                    feedback+=' Verified example: '+json.dumps(old['parts'])
                    assisted=True
                parts=propose(task,feedback)""")
    edit("train=96,holdout=64","train=len(train),holdout=64")
    edit("if not old or source.startswith('qwen'):", "if not old or source!='memory' or not memory.exists():")
    edit("            tmp.replace(memory)","            if source!='reference':ctrl.backup(memory)\n            tmp.replace(memory)")
    edit("used_prior=bool(old),source=source","used_prior=assisted or source=='memory',source=source,first_pass=source=='qwen',replayed=len(extra)")
    edit("task=list(TASKS)[index%len(TASKS)]","task=ctrl.choose(OUT,list(TASKS),index)")
    edit("            try:\n                with lock(ROOT/'xld/worker.lock'):", "            entered=False\n            try:\n                with lock(ROOT/'xld/worker.lock'):\n                    entered=True")
    edit("            except PermissionError as e:\n                report['reason']=str(e)","            except PermissionError as e:\n                if entered:raise\n                report['reason']='shared worker busy'")
else:
    edit("prior=json.loads(memory.read_text()) if memory.exists() else {}", """def validate(data):
        order=data['order']
        if type(order)!=list or any(type(i)!=int for i in order) or sorted(order)!=list(range(4)):
            raise ValueError('order')
    prior=ctrl.recall(memory,validate) or {}""")
    edit('order=order[::-1]','order=ctrl.irq_order(train)')
    edit('    tmp.replace(memory)','    if not before:ctrl.backup(memory)\n    tmp.replace(memory)')
compile(s,str(p),'exec')
with p.with_suffix('.before-adaptive').open('xb') as f:
    f.write(raw)
tmp=p.with_suffix('.new')
tmp.write_text(s,encoding='utf-8')
if p.read_bytes()!=raw:
    raise ValueError('concurrent change')
tmp.replace(p)
print('installed',p.name)
