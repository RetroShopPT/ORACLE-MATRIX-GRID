"""Compare D0 against actual single-op execution on five Musashi profiles."""
from pathlib import Path
import hashlib
from translate45 import OPS
SRC=Path.home()/'Library/CodexBuilds/AmigaRecompKit-XTREME-C19/build/c19-oracle/sources.ny4IHi/musashi'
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
DECLS
int main(void){
 unsigned cpus[]={M68K_CPU_TYPE_68000,M68K_CPU_TYPE_68010,M68K_CPU_TYPE_68020,M68K_CPU_TYPE_68030,M68K_CPU_TYPE_68040};
 unsigned ops[]={OPCODES};
 uint32_t (*functions[])(uint32_t,uint32_t)={FUNCTIONS};
 m68k_init();
 unsigned count=0;
 for(unsigned p=0;p<5;p++){
  m68k_set_cpu_type(cpus[p]);
  for(unsigned i=0;i<10;i++){
   opcode=ops[i];
   m68k_pulse_reset();m68k_execute(1);
   uint32_t x=0,y=0xffffffff;
   for(unsigned j=0;j<128;j++){
    m68k_set_reg(M68K_REG_PC,0x100);
    m68k_set_reg(M68K_REG_D0,x);
    m68k_set_reg(M68K_REG_D1,y);
    m68k_execute(1);
    if(m68k_get_reg(NULL,M68K_REG_PC)!=0x102 || m68k_get_reg(NULL,M68K_REG_D0)!=functions[i](x,y) ||
       m68k_get_reg(NULL,M68K_REG_D1)!=y){fprintf(stderr,"CPU %u opcode %x case %u\n",cpus[p],opcode,j);return 1;}
    count++;
    x=x*1664525u+1013904223u;y=y*22695477u+1u;
   }
  }
 }
 printf("%u",count);
}
"""
def differential(w,run):
    files=sorted(p for p in SRC.rglob('*') if p.is_file() and len(p.relative_to(SRC).parts)<3 and p.parent in (SRC,SRC/'softfloat') and not p.name.startswith('.'))
    data={str(p.relative_to(SRC)):p.read_bytes() for p in files}
    if hashlib.sha256(b''.join(n.encode()+hashlib.sha256(v).digest() for n,v in data.items())).hexdigest()!='0f70b8b0b843737b32354e457b3f95f9a241bf69a5c9a1ad193cae7e1e05ea73':
        raise ValueError('review Musashi')
    (w/'softfloat').mkdir()
    for name,value in data.items():
        (w/name).write_bytes(value)
    names=['f'+str(i) for i in range(len(OPS))]
    decls=''.join('extern uint32_t '+f+'(uint32_t,uint32_t);' for f in names)
    (w/'diff.c').write_text(HARNESS.replace('DECLS',decls).replace('FUNCTIONS',','.join(names)).replace('OPCODES',','.join(map(str,OPS))))
    run(w,'/usr/bin/clang','m68kmake.c','-o','gen')
    run(w,'./gen')
    run(w,'/usr/bin/clang','diff.c','op.s','m68kcpu.c','m68kops.c','softfloat/softfloat.c','-o','diff')
    if run(w,'./diff')!='6400':
        raise ValueError('incomplete CPU differential')
