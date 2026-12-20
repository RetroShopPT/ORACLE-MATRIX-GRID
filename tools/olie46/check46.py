from pathlib import Path
import tempfile,hashlib,subprocess,sys,os,json,time
from translate46 import TABLE,emit,label
BASE=Path(__file__).resolve().parent
WIN=os.name=='nt'
TOOLS=BASE.parent/'toolchains/llvm-mingw-20261215-ucrt-x86_64/bin'
SRC=BASE/'lab46/musashi' if WIN else Path.home()/'Library/CodexBuilds/AmigaRecompKit-XTREME-C19/build/c19-oracle/sources.ny4IHi/musashi'
CC=TOOLS/'clang.exe' if WIN else '/usr/bin/clang'
HARNESS=r"""
#include "m68k.h"
#include <stdint.h>
#include <stdio.h>
static unsigned opcode;
unsigned m68k_read_memory_16(unsigned a){return a==0x100?opcode:a==6?0x100:0x4e71;}
unsigned m68k_read_memory_8(unsigned a){return (m68k_read_memory_16(a&~1u)>>((1-a%2)*8))&255;}
unsigned m68k_read_memory_32(unsigned a){return (m68k_read_memory_16(a)<<16)|m68k_read_memory_16(a+2);}
void m68k_write_memory_8(unsigned a,unsigned v){}
void m68k_write_memory_16(unsigned a,unsigned v){}
void m68k_write_memory_32(unsigned a,unsigned v){}
void m68k_write_memory_32_pd(unsigned a,unsigned v){}

#ifdef NATIVE
DECLS
#endif
int main(void){
 unsigned cpus[]={M68K_CPU_TYPE_68000,M68K_CPU_TYPE_68010,M68K_CPU_TYPE_68020,M68K_CPU_TYPE_68030,M68K_CPU_TYPE_68040};
 unsigned ops[]={OPCODES};
#ifdef NATIVE
 unsigned long long (*fn[])(unsigned,unsigned,unsigned)={FUNCTIONS};
#endif
 unsigned edges[]={0,1,127,128,255,256,32767,32768,65535,65536,0x7fffffff,0x80000000,0xffffffff};
 m68k_init();
 for(unsigned p=0;p<5;p++){
  m68k_set_cpu_type(cpus[p]);
  for(unsigned i=0;i<100;i++){
   opcode=ops[i];m68k_pulse_reset();m68k_execute(1);
   unsigned a=42,b=171;
   for(unsigned j=0;j<128;j++){
    unsigned x=j<65?edges[j%13]:a,y=j<65?edges[(j/13+2*j)%13]:b,cc=j%32;
    a=a*1664525u+1013904223u;b=b*22695477u+1u;
    m68k_set_reg(M68K_REG_PC,0x100);
    m68k_set_reg(M68K_REG_SR,0x2000|cc);
    m68k_set_reg(M68K_REG_D0,x);m68k_set_reg(M68K_REG_D1,y);
    m68k_execute(1);
    unsigned d=m68k_get_reg(NULL,M68K_REG_D0),flags=m68k_get_reg(NULL,M68K_REG_SR)&31;
    if(m68k_get_reg(NULL,M68K_REG_PC)!=0x102 || m68k_get_reg(NULL,M68K_REG_D1)!=y)return 2;
#ifdef NATIVE
    if(fn[i](x,y,cc)!=(((unsigned long long)flags<<32)|d))return 3;
#endif
    printf("%u %u %u %u %u %u %u\n",p,opcode,x,y,cc,d,flags);
   }
  }
 }
}
"""
def run(w,*args):
    return subprocess.check_output(args,cwd=w,text=True,timeout=100)
def arm(w):
    sys.path.insert(0,str(BASE/'lab46/vendor'))
    from unicorn import Uc,UC_ARCH_ARM64,UC_MODE_ARM
    from unicorn.arm64_const import UC_ARM64_REG_X0,UC_ARM64_REG_X1,UC_ARM64_REG_X2,UC_ARM64_REG_LR,UC_ARM64_REG_PC
    run(w,CC,'--target=aarch64-none-elf','-O2','-ffreestanding','-mgeneral-regs-only','-fno-slp-vectorize','-fno-vectorize','-c','ops.c','-o','ops.o')
    rel=run(w,TOOLS/'llvm-readelf.exe','-r','ops.o')
    if 'R_AARCH64' in rel: raise ValueError(rel[:300])
    run(w,TOOLS/'llvm-objcopy.exe','-O','binary','--only-section=.text','ops.o','ops.bin')
    symbols={v[2]:int(v[0],16) for line in run(w,TOOLS/'llvm-nm.exe','ops.o').splitlines() if len(v:=line.split())==3 and v[1]=='T'}
    u=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
    u.mem_map(0x10000,0x20000)
    u.mem_write(0x10000,(w/'ops.bin').read_bytes())
    def execute(op,x,y,cc):
        for reg,val in zip((UC_ARM64_REG_X0,UC_ARM64_REG_X1,UC_ARM64_REG_X2,UC_ARM64_REG_LR),(x,y,cc,0x2fff0)):
            u.reg_write(reg,val)
        u.emu_start(0x10000+symbols['op'+str(op)],0x2fff0,count=256)
        if u.reg_read(UC_ARM64_REG_PC)!=0x2fff0:
            raise ValueError('incomplete')
        return u.reg_read(UC_ARM64_REG_X0)
    return execute

def main(w):
    files=sorted(p for p in SRC.rglob('*') if p.is_file() and len(p.relative_to(SRC).parts)<3 and p.parent in (SRC,SRC/'softfloat') and not p.name.startswith('.'))
    data={str(p.relative_to(SRC)):p.read_bytes() for p in files}
    if hashlib.sha256(b''.join(n.encode()+hashlib.sha256(v).digest() for n,v in data.items())).hexdigest()!=('7e896a6ac33b2995d110c0d7af6966ffcf46c068baa230923044fa6673dd2bdf' if WIN else '0f70b8b0b843737b32354e457b3f95f9a241bf69a5c9a1ad193cae7e1e05ea73'):
        raise ValueError('review Musashi')
    (w/'softfloat').mkdir()
    for name,value in data.items():
        (w/name).write_bytes(value)

    names=['op'+str(op) for op in TABLE]
    decls=''.join('extern unsigned long long '+f+'(unsigned,unsigned,unsigned);' for f in names)
    (w/'diff.c').write_text(HARNESS.replace('DECLS',decls).replace('FUNCTIONS',','.join(names)).replace('OPCODES',','.join(map(str,TABLE))))
    (w/'ops.c').write_text(''.join(map(emit,TABLE)))
    ext='.exe' if WIN else ''
    run(w,CC,'m68kmake.c','-o','gen'+ext)
    run(w,w/('gen'+ext))
    run(w,CC,'diff.c','m68kcpu.c','m68kops.c','softfloat/softfloat.c',*([] if WIN else ['-DNATIVE','ops.c','-O2']),'-o','diff'+ext)
    lines=run(w,w/('diff'+ext)).splitlines()
    if len(lines)!=64000:
        raise ValueError('incomplete reference')
    fn=arm(w) if WIN else None
    samples=[]
    for line in lines:
        p,op,x,y,cc,d,flags=map(int,line.split())
        if WIN:
            actual=fn(op,x,y,cc)
            if actual!=(flags<<32|d):
                raise ValueError((label(op),p,x,y,cc,d,flags,actual&0xffffffff,actual>>32))
        if p==0:
            samples.append([op,x,y,cc,d,flags])
    return samples

if __name__=='__main__' and not (BASE/'PAUSE').exists():
    report=dict(time=int(time.time()),ok=False)
    try:
        with tempfile.TemporaryDirectory(dir=BASE) as t:
            rows=main(Path(t))
        raw=json.dumps(rows).encode()
        tmp=BASE/'vectors46.tmp'
        tmp.write_bytes(raw)
        tmp.replace(BASE/'vectors46.json')
        report.update(ok=True,platform='Unicorn' if WIN else 'native',comparisons=64000,sha=hashlib.sha256(raw).hexdigest())
    except Exception as e:
        report['error']=str(e)[:320]
        raise
    finally:
        tmp=BASE/'report46.tmp'
        tmp.write_text(json.dumps(report))
        tmp.replace(BASE/'report46.json')
        print(report)
