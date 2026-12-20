from pathlib import Path
import tempfile,hashlib,subprocess,random,json,os,time
from translate45 import OPS,CPUS,translate,result,pixel
BASE=Path(__file__).resolve().parent
NEO=Path.home()/'Developer/amiga-neochipset-nc27/neo-chipset'
PINS={
'advanced_blit_batch.c':(NEO,'5974ff45b2c88a6f2f4f8273a3d5efdc766893a9b5f158f34a076e1dce41f6f4'),
'advanced_blit_batch.h':(NEO,'f17ee443d790e263e206b17eb79caa5d6a13bb4b594c5e8eb3c584741d88dae1'),
'AROSHostPreflight.swift':(Path.home()/'Development/AROS-Mac/tools/host-preflight','3c8041e480c0c828d8f0c308a3365c3dc49a390b2d5f613ae285646ce4441159'),
'agnus_blitter_minterm.v':(BASE/'rtl45','476dcb16a5f8ba4838b0a1c19db81b24339c1870089d385bd753fdf2705e4039'),
'sigma_delta_dac.v':(BASE/'rtl45','352d31dd185bce14d9d1e8a4999fbb5f2b5b2e42b048bdc9f4b828119cc5127a')}
def run(w,*args):
    return subprocess.check_output(args,cwd=w,text=True,timeout=60,env=dict(os.environ,PATH='/opt/homebrew/bin:/usr/bin:/bin')).strip()

def arm(w):
    asm='.text\n'
    c='#include <stdint.h>\n'
    for i,op in enumerate(OPS):
        asm+=f'.p2align 2\n.globl _f{i}\n_f{i}:\n {translate(68000,op)}\n ret\n'
        c+=f'extern uint32_t f{i}(uint32_t,uint32_t);\n'
    c+='int main(void){\n'
    rng=random.Random(4501)
    for i in range(len(OPS)):
        for j in range(128):
            x,y=rng.getrandbits(32),rng.getrandbits(32)
            if j<6:
                x=[0,1,32767,32768,0x80000000,0xffffffff][j]
                y=0xffffffff-x
            c+=f'if(f{i}({x}u,{y}u)!={result(i,x,y)}u)return {i+1};\n'
    (w/'op.s').write_text(asm)
    (w/'op.c').write_text(c+'return 0;}')
    run(w,'/usr/bin/clang','-arch','arm64','op.s','op.c','-o','arm')
    run(w,'./arm')

C=r"""
#include "advanced_blit_batch.h"
#include <stdio.h>
int main(void){
 uint16_t a[16],b[16],c[16],s[16],n[16];
 for(unsigned m=0;m<256;m++){
  for(unsigned j=0;j<16;j++){
   a[j]=0xf0f0u^(j*139u);b[j]=0xccccu^(j*271u);c[j]=0xaaaau^(j*797u);
  }
  if(!neo_blit_batch_scalar(m,a,b,c,s,16)||!neo_blit_batch_neon(m,a,b,c,n,16))return 2;
  for(unsigned j=0;j<16;j++){
   if(s[j]!=n[j])return 3;
   printf("%u\n",s[j]);
  }
 }
}
"""
TB=r"""
module tb;
reg [7:0] mt,din;
reg [15:0] a,b,c;
wire [15:0] q;
reg clk=0,rst=0;
wire dout;
integer m,j,s;
agnus_blitter_minterm dut(mt,a,b,c,q);
sigma_delta_dac dac(dout,din,clk,rst);
initial begin
 din=0; #1; rst=1; #1; rst=0; s=256;
 if(dout!==1'b1)$fatal(1,"reset");
 for(m=0;m<256;m=m+1)begin
  mt=m;
  for(j=0;j<16;j=j+1)begin
   a=16'hf0f0^(j*139); b=16'hcccc^(j*271); c=16'haaaa^(j*797);
   din=(m*31+j*19)&255; #1; clk=1; #1;
   if(dout!==(!s[9]))$fatal(1,"DAC mismatch");
   s=(s+din-(s[9]?256:0))&1023;
   clk=0; #1; $display("%0d",q);
  end
 end
 $finish;
end
endmodule
"""
def check(w):
    for name,(root,pin) in PINS.items():
        data=(root/name).read_bytes()
        if hashlib.sha256(data).hexdigest()!=pin:
            raise ValueError(name+' revision')
        (w/name).write_bytes(data)
    run(w,'/usr/bin/swiftc','AROSHostPreflight.swift','-o','host')
    host=dict(x.split('=',1) for x in run(w,'./host').splitlines() if '=' in x)
    if host['ARCH']!='arm64' or host['AROS_HOST_PREFLIGHT']!='RESERVE_OK' or int(host['MINIMUM_RESERVE_GIB'])!=20:
        raise ValueError('AROS host gate')
    arm(w)
    from musashi45 import differential
    differential(w,run)
    (w/'check.c').write_text(C)
    run(w,'/usr/bin/clang','-O2','advanced_blit_batch.c','check.c','-o','blit')
    neo=list(map(int,run(w,'./blit').split()))
    (w/'tb.sv').write_text(TB)
    run(w,'/opt/homebrew/bin/iverilog','-g2012','-s','tb','-o','sim','tb.sv','agnus_blitter_minterm.v','sigma_delta_dac.v')
    rtl=[int(x) for x in run(w,'/opt/homebrew/bin/vvp','sim').splitlines() if x.isdigit()]
    ref=[pixel(m,0xf0f0^(139*j),0xcccc^(271*j),0xaaaa^(797*j)) for m in range(256) for j in range(16)]
    if not neo==rtl==ref:
        raise ValueError('blitter differential')
    return dict(musashi=6400,arm=1280,blit=len(neo),dac=len(rtl),aros=20)

if __name__=='__main__' and not (BASE/'PAUSE').exists():
    status=dict(time=int(time.time()),ok=False)
    try:
        with tempfile.TemporaryDirectory(dir=BASE) as t:
            status.update(check(Path(t)))
            status['ok']=True
    except Exception as e:
        status['error']=str(e)[:256]
        raise
    finally:
        tmp=BASE/'checks45.tmp'
        tmp.write_text(json.dumps(status))
        tmp.replace(BASE/'checks45.json')
        print(status)
