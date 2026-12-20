"""Local typed expression synthesis for complete, pure C functions."""
import ast, json, random, sys, time, urllib.request, tempfile
from pathlib import Path
from lab42 import ROOT, snapshot, build
from curriculum42 import problem
from guard import lock, gate
sys.path.insert(0,str(ROOT/'xld'))
from oracle_priority import training_blocked

OUT=ROOT/'olie-specialist-c68k-arm64-v1'/'functions43'
MODEL='qwen2.5-coder:7b-instruct-q4_K_M'
TASKS={
'clock':('AmigaRecompKit neo68k_clock_cost. Compute quarter cycles. x internal cycles at speed n (1,2,4), y fixed ticks at normal speed. Each normal cycle or tick costs four units.',
         ('4*x//n','4*y','a+b')),
'endian':('ORACLE curriculum42 endian. Swap bytes of the low 16 bits of x. Ignore y and n.',
          ('(x & 255)<<8','(x>>8)&255','a|b')),
'rotate':('ORACLE curriculum42 rotate low 16 bits of x left by n (1..12) within 16 bits. Ignore y.',
          ('(x<<n)&65535','(x&65535)>>(16-n)','a|b'))}
OPS={ast.Add:'+',ast.Sub:'-',ast.Mult:'*',ast.FloorDiv:'/',ast.BitAnd:'&',
     ast.BitOr:'|',ast.BitXor:'^',ast.LShift:'<<',ast.RShift:'>>'}

def render(node,names):
    if isinstance(node,ast.Name) and node.id in names:
        return node.id
    if isinstance(node,ast.Constant) and type(node.value)==int and 0<=node.value<=4294967295:
        return str(node.value)+'ULL'
    if isinstance(node,ast.BinOp) and type(node.op) in OPS:
        left=render(node.left,names)
        right=render(node.right,names)
        if isinstance(node.op,ast.FloorDiv) and not (right=='n' or right.endswith('ULL') and right!='0ULL' and isinstance(node.right,ast.Constant)):
            raise ValueError('divisor')
        if isinstance(node.op,(ast.LShift,ast.RShift)):
            right='('+right+' & 63ULL)'
        return '('+left+OPS[type(node.op)]+right+')'
    raise ValueError('unsupported expression')

def function(task,parts):
    if not isinstance(parts,(list,tuple)) or len(parts)!=3:
        raise ValueError('three expressions required')
    expressions=[]
    for i,part in enumerate(parts):
        if not isinstance(part,str) or len(part)>140 or not part.isascii():
            raise ValueError('expression')
        tree=ast.parse(part.strip(),mode='eval')
        if len(list(ast.walk(tree)))>55:
            raise ValueError('size')
        expressions.append(render(tree.body,set('xyn'+'ab'[:i])))
    a,b,result=expressions
    return f"""uint64_t olie_{task}(uint64_t x, uint64_t y, uint64_t n) {{
    const uint64_t a = {a};
    const uint64_t b = {b};
    (void)x; (void)y; (void)n; (void)a; (void)b;
    return {result};
}}"""

def propose(task,feedback):
    schema=dict(type='object',properties={k:dict(type='string') for k in ('a','b','result')},
                required=['a','b','result'],additionalProperties=False)
    hints={
        'clock':'Set a to the scaled cost of x (multiply by four before division), b to four times y. Add both.',
        'endian':'Set a to low byte shifted left eight, b to next byte shifted right into low byte and masked to 255. Combine with OR.',
        'rotate':'Set a to x shifted left by n then masked to 16 bits, b to low 16 bits shifted right by (16 minus n). Combine with OR.'}
    prompt=TASKS[task][0]+' '+hints[task]+"""
Design a complete function as JSON with three strings. a is an expression in x,y,n. b may also use a. result may use all five variables. Use Python unsigned integer expressions with + - * // & | ^ << >> only, no statements or calls. Divide only by n or positive literals. All three fields must be expressions. No variable assignments.
"""+feedback
    body=dict(model=MODEL,prompt=prompt,format=schema,stream=False,keep_alive=0,
              options=dict(temperature=0,num_predict=150,num_ctx=2048))
    req=urllib.request.Request('http://127.0.0.1:11435/api/generate',json.dumps(body).encode(),{'Content-Type':'application/json'})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req,timeout=65) as r:
        out=json.load(r)
    if not out.get('done') or out.get('done_reason')=='length':
        raise ValueError('incomplete')
    answer=json.loads(out['response'])
    return [answer[k] for k in ('a','b','result')]

def vectors(task,seed,holdout):
    rng=random.Random(seed)
    rows=[]
    for i in range(64 if holdout else 96):
        x,y=rng.getrandbits(32),rng.getrandbits(32)
        if not holdout and i<6:
            x=[0,1,255,256,65535,4294967295][i]
            y=0 if i%2 else 4294967295
        n=rng.randrange(1,13)
        if task=='clock':
            n=1<<(n%3)
            expected=4*x//n+4*y
        else:
            expected=int(problem(1 if task=='endian' else 3,x,y,n)[1])
        rows.append((x,y,n,expected))
    return rows

def assess(w,task,parts,rows):
    code=function(task,parts)
    cases=',\n'.join('{%dULL,%dULL,%dULL,%dULL}'%row for row in rows)
    check=''
    if task=='clock':
        check='uint64_t ref; if(!neo68k_clock_cost(n,x,y,&ref)||ref!=v[i][3]) return 2;'
    harness="""#include "neo68k_clock.h"
#include <stdio.h>
CODE
static const uint64_t v[][4]={CASES};
int main(void){
 for(unsigned i=0;i<sizeof v/sizeof *v;i++){
  uint64_t x=v[i][0],y=v[i][1],n=v[i][2];
  CHECK
  uint64_t actual=olie_TASK(x,y,n);
  if(actual!=v[i][3]){printf("%u %llu",i,(unsigned long long)actual);return 0;}
 }
 puts("PASS");return 0;
}
""".replace('CODE',code).replace('CASES',cases).replace('CHECK',check).replace('TASK',task)
    (w/'verify.c').write_text(harness)
    output=build(w,'verify','verify.c')
    if output=='PASS':
        return None
    i,got=map(int,output.split())
    x,y,n,want=rows[i]
    return f'x={x}, y={y}, n={n}: expected {want}, got {got}'

def learn(w,task,seed,use_model):
    memory=OUT/(task+'.json')
    old=json.loads(memory.read_text()) if memory.exists() else None
    train=vectors(task,seed,False)
    test=vectors(task,seed+1,True)
    attempts=[]
    feedback=''
    if old:
        feedback='Previously verified example: '+json.dumps(old['parts'])
    for source in (['qwen','qwen-repair'] if use_model else [])+(['memory'] if old else [])+['reference']:
        if source.startswith('qwen'):
            if training_blocked(ROOT):
                return dict(status='deferred',attempts=attempts)
            try:
                parts=propose(task,feedback)
                function(task,parts)
            except (ValueError,KeyError,TypeError,SyntaxError,OSError) as exc:
                attempts.append([source,type(exc).__name__])
                feedback='Retry with only the allowed syntax.'
                continue
        else:
            parts=old['parts'] if source=='memory' else TASKS[task][1]
        try:
            error=assess(w,task,parts,train)
        except RuntimeError as exc:
            if not source.startswith('qwen') or 'verify.c:' not in str(exc):
                raise
            attempts.append([source,'compiler rejection'])
            feedback='Rewrite using simpler unsigned expressions. '+str(exc)[:240]
            continue
        attempts.append([source,error or 'pass'])
        if error:
            feedback='Correct '+json.dumps(parts)+' using this failure: '+error
            continue
        if assess(w,task,parts,test):
            return dict(status='quarantine',attempts=attempts)
        entry=dict(task=task,source=source,parts=parts,code=function(task,parts),
                   specification=TASKS[task][0],seed=seed,train=96,holdout=64)
        if not old or source.startswith('qwen'):
            tmp=OUT/(task+'.tmp')
            tmp.write_text(json.dumps(entry))
            tmp.replace(memory)
        return dict(status='verified',attempts=attempts,used_prior=bool(old),source=source)
    return dict(status='failed',attempts=attempts)

def main():
    OUT.mkdir(exist_ok=True,parents=True)
    seed=int(time.time())
    report=dict(time=seed,status='deferred')
    try:
        if (OUT.parent/'PAUSE').exists() or (Path(__file__).parent/'PAUSE').exists() or training_blocked(ROOT):
            return
        with tempfile.TemporaryDirectory(dir=OUT) as t:
            w=Path(t)
            snapshot(w)
            cursor=OUT/'cursor'
            index=int(cursor.read_text()) if cursor.exists() else 0
            task=list(TASKS)[index%len(TASKS)]
            report['task']=task
            try:
                with lock(ROOT/'xld/worker.lock'):
                    try:
                        gate(ROOT,time.monotonic(),True)
                    except RuntimeError as e:
                        report['reason']=str(e)
                        return
                    report.update(learn(w,task,seed,True))
            except PermissionError as e:
                report['reason']=str(e)
                return
            if report['status']!='deferred':
                cursor.write_text(str(index+1))
    except Exception as e:
        report.update(status='failed',error=str(e)[:400])
        raise
    finally:
        print(report)
        with (OUT/'history.jsonl').open('a') as f:
            print(json.dumps(report),file=f)

if __name__=='__main__':
    main()
