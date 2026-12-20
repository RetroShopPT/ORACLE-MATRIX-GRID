"""Native M1 instruction cost estimates and local MLX evaluation."""
from pathlib import Path
import subprocess,json,time,os,re,sys
from translate45 import OPS
base=Path(__file__).resolve().parent
def run():
    report={'time':int(time.time()),'mca':[]}
    asm=[v[1] for v in OPS.values()]
    for i in range(len(asm)):
        code='\n'.join((asm*2)[i:i+4])+'\n'
        out=subprocess.check_output(['/opt/homebrew/opt/llvm/bin/llvm-mca','-mtriple=aarch64','-mcpu=apple-m1','-iterations=100'],input=code,text=True,timeout=15)
        report['mca'].append(float(re.search(r'Block RThroughput:\s*([0-9.]+)',out)[1]))
    os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1')
    from mlx_lm import load,generate
    model,tok=load(str(Path.home()/'Developer/XTREME-Development-Orchestrator/state/olie/models/Qwen2.5-Coder-0.5B-Instruct-4bit'))
    results=[]
    for q,a in [('D0=1 D1=2. ADD.L D1,D0. D0?',3),('w0=15 w1=3. eor w0,w0,w1. w0?',12),('MOVEQ #-1,D0. Unsigned 32-bit D0?',4294967295)]:
        prompt=tok.apply_chat_template([{'role':'user','content':q+' Return only the decimal integer.'}],tokenize=False,add_generation_prompt=True)
        ans=generate(model,tok,prompt=prompt,max_tokens=16,verbose=False).strip()
        results.append(ans==str(a))
    report.update(mlx=results)
    (base/'mac47.tmp').write_text(json.dumps(report))
    (base/'mac47.tmp').replace(base/'mac47.json')
    print(report)
if __name__=='__main__' and not (base/'PAUSE').exists():run()
