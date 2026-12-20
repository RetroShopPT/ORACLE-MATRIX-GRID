import sys,json,time,os,random,subprocess
from pathlib import Path
import extra47 as c
from translate45 import OPS,result
from translate46 import TABLE
L=c.LAB
sys.path[:0]=[str(L/'vendor'),str(c.BASE/'lab46/vendor')]
def blocks():
    import capstone as cs,keystone as ks
    from unicorn import Uc,UC_ARCH_ARM64,UC_MODE_ARM
    from unicorn.arm64_const import UC_ARM64_REG_X0,UC_ARM64_REG_X1
    dis=cs.Cs(cs.CS_ARCH_M68K,cs.CS_MODE_BIG_ENDIAN|cs.CS_MODE_M68K_000)
    for op,(name,w,n) in TABLE.items():
        decoded=next(dis.disasm(op.to_bytes(2,'big'),0))
        if decoded.mnemonic.split('.')[0].upper()!=name:raise ValueError((op,name,decoded.mnemonic))
    a=ks.Ks(ks.KS_ARCH_ARM64,ks.KS_MODE_LITTLE_ENDIAN)
    u=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
    u.mem_map(0x10000,0x20000)
    for i in range(1000):
        rng=random.Random(i+470000)
        x=(i*2654435761+777)%2**32
        y=rng.getrandbits(32)
        seq=rng.sample(range(10),i%3+2)
        asm=';'.join(list(OPS.values())[op][1] for op in seq)
        blob=bytes(a.asm(asm)[0])
        addr=0x10000+i*64
        u.mem_write(addr,blob)
        u.reg_write(UC_ARM64_REG_X0,x)
        u.reg_write(UC_ARM64_REG_X1,y)
        u.emu_start(addr,addr+len(blob),count=8)
        for op in seq:x=result(op,x,y)
        if u.reg_read(UC_ARM64_REG_X0)!=x:raise ValueError(i)
    print('PASS 100 decodes and 1000 AArch64 blocks')

def rates():
    import optuna
    optuna.logging.set_verbosity(optuna.logging.ERROR)
    reports=[]
    for p in sorted((c.BASE.parent/'olie-specialist-c68k-arm64-v1/runs').glob('continuous-*/report.json')):
        r=json.loads(p.read_bytes())
        if r.get('evaluation_scope')=='v47_blocks':
            reports.append(r)
    choices=[0.000025,0.00005]
    out={}
    for d in c.DOM:
        study=optuna.create_study(direction='maximize',sampler=optuna.samplers.TPESampler(seed=47+len(reports),n_startup_trials=4))
        for r in reports:
            if r['domain']!=d or r['learning_rate'] not in choices:continue
            v=r['scores']['validation']
            score=v['candidate']-v['baseline']-2*v['regressions']
            study.add_trial(optuna.trial.create_trial(params={'lr':r['learning_rate']},distributions={'lr':optuna.distributions.CategoricalDistribution(choices)},value=score))
        last=study.trials[-1].value if study.trials else None
        out[d]=study.ask().suggest_categorical('lr',choices) if study.trials else choices[0]
        if last is not None and last<0:out[d]=choices[0]
    tmp=L/'rates.tmp'
    tmp.write_text(json.dumps(out))
    tmp.replace(L/'rates.json')
    print('rates',out,'observed',len(reports))
if __name__=='__main__':
    blocks()
    rates()
