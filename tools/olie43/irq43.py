"""Fresh C19 differential checks and synthesis from agreeing IRQ records."""
import hashlib, json, os, subprocess, tempfile, time
from pathlib import Path

OUT=Path(__file__).resolve().parent
BASE=Path.home()/'Library/CodexBuilds/AmigaRecompKit-XTREME-C19/build/c19-oracle'
PINS={
'neo/ark_perf_aot_test':'a41152fa322a006349ead4d977363a29e9ff164cfa2bff45acf6a8b32709fcdb',
'musashi':'8cd571600bf694011b092e12deaabe93255e3310aa5a44489b70dbcc8ad1b18f',
'moira-default':'2e9d090ebb0647cf824f64d68d532781ef718366b77fb5e7b44513508c1d8c9d',
'moira-precise':'e68ac793c4a2d8642c74fcab2d63e19da2b6ebf9e08ef0fd7dfc4f69aaaf57b6'}

def records(name,w):
    exe=BASE/name
    if hashlib.sha256(exe.read_bytes()).hexdigest()!=PINS[name]:
        raise ValueError('review changed binary '+name)
    lines=subprocess.check_output([exe]+(['--irq-oracle'] if name.startswith('neo/') else []),
                                  cwd=w,timeout=30,text=True)
    data={}
    for line in lines.splitlines():
        if not line.startswith('C19 '):
            continue
        row=line.split()
        key=int(row[1]),int(row[2])
        if len(row)!=37 or key in data or int(row[-1])!=(72 if name=='moira-default' else 116):
            raise ValueError((name,key,'record or timing'))
        data[key]=tuple(int(n,16) for n in row[3:-1])
    if set(data)!={(s,i) for s in range(2) for i in range(1,97)}:
        raise ValueError('incomplete '+name)
    return data

def check(w,rows,order):
    expr=' | '.join(f'((uint32_t)p[{j}] << {8*i})' for i,j in enumerate(order))
    code='uint32_t irq_word(const uint8_t p[4]) { return '+expr+'; }'
    body=''.join('if(irq_word((uint8_t[]){%d,%d,%d,%d})!=%du) bad++;\n'%(*r[19:23],r[4]) for r in rows)
    (w/'irq.c').write_text('#include <stdint.h>\n'+code+'\nint main(void){int bad=0;\n'+body+'return bad;}')
    subprocess.run(['/usr/bin/clang','-std=c17','-Wall','-Werror','irq.c','-o','irq'],cwd=w,check=True,timeout=25)
    rc=subprocess.run([w/'irq'],cwd=w,timeout=5).returncode
    if not 0<=rc<=len(rows):
        raise ValueError('execution')
    return code,rc

def main(w):
    neo,*refs=[records(n,w) for n in PINS]
    for name,ref in zip(list(PINS)[1:],refs):
        for key in neo:
            if neo[key]!=ref[key]:
                raise ValueError((name,key,'architectural mismatch'))
    # Split by seed so the two supervisor modes never straddle the split.
    train=[v for (_,i),v in neo.items() if i<=72]
    test=[v for (_,i),v in neo.items() if i>72]
    memory=OUT/'irq-memory.json'
    prior=json.loads(memory.read_text()) if memory.exists() else {}
    order=prior.get('order',[0,1,2,3])
    if sorted(order)!=list(range(4)) or any(type(i)!=int for i in order):
        raise ValueError('order')
    _,before=check(w,train,order)
    if before:
        order=order[::-1]
    code,after=check(w,train,order)
    if after or check(w,test,order)[1]:
        raise ValueError('rejected')
    tmp=w/'memory'
    tmp.write_text(json.dumps(dict(order=order,code=code,pins=PINS)))
    tmp.replace(memory)
    return dict(status='passed',comparisons=576,train=len(train),test=len(test),
                initial_errors=before,final_errors=after,reused=bool(prior))

if __name__=='__main__' and not (OUT/'PAUSE').exists():
    try:
        with tempfile.TemporaryDirectory(dir=OUT) as t:
            result=main(Path(t))
    except Exception as e:
        result=dict(status='failed',error=str(e)[:300])
        raise
    finally:
        result['time']=time.time()
        print(result)
        with (OUT/'irq-history.jsonl').open('a') as f:
            print(json.dumps(result),file=f)
