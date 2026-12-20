from pathlib import Path
import tempfile,hashlib,subprocess,sys,os,json,time
BASE=Path(__file__).resolve().parent
WIN=os.name=='nt'
NEO=BASE/'lab46' if WIN else Path.home()/'Developer/amiga-neochipset-nc27/neo-chipset'
C=r"""
#include "advanced_codes.h"
#include <string.h>
int main(void){
 uint16_t p[8]; uint8_t s[16],n[16]; unsigned x=42;
 for(unsigned k=1;k<=8;k++)for(unsigned i=0;i<256;i++){
  for(int b=0;b<8;b++){x=x*1664525u+1013904223u;p[b]=x>>16;}
  if(!neo_advanced_codes16_scalar(p,k,s)||!neo_advanced_codes16(p,k,n)||memcmp(s,n,16))return 2;
#ifdef __aarch64__
  if(!neo_advanced_codes16_neon(p,k,n)||memcmp(s,n,16))return 3;
#endif
  for(int j=0;j<16;j++){
   unsigned ref=0;
   for(int b=k-1;b>=0;b--)ref=2*ref+((p[b]>>(15-j))&1);
   if(ref!=s[j])return 4;
  }
 }
 memset(n,99,16);
 if(neo_advanced_codes16(p,0,n)||neo_advanced_codes16(p,9,n))return 5;
 for(int i=0;i<16;i++)if(n[i]!=99)return 6;
}
"""
TB=r"""
module tb;
reg desc;reg [3:0] shift;reg [15:0] a,b;wire [15:0] out;
integer i,j,k;reg [15:0] want;
agnus_blitter_barrelshifter dut(desc,shift,a,b,out);
initial begin
 for(i=0;i<2;i=i+1)for(j=0;j<16;j=j+1)for(k=0;k<256;k=k+1)begin
  desc=i;shift=j;a=k*251+19;b=k*71+32;#1;
  want=desc ? (({a,b}<<j)>>16) : ({b,a}>>j);
  if(out!==want)$fatal(1,"barrel mismatch %0d %0d %0d",i,j,k);
 end
 $display("PASS8192");$finish;
end
endmodule
"""
def checked(src,pin,w):
    raw=src.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=pin:
        raise ValueError('review '+src.name)
    (w/src.name).write_bytes(raw)
def checks(w):
    def run(*cmd):
        return subprocess.check_output(cmd,cwd=w,timeout=100,text=True,env=dict(os.environ,PATH=str(bin)+os.pathsep+str(bin.parent/'lib')+os.pathsep+os.environ.get('PATH','')))
    checked(NEO/'advanced_codes.c','2aa5bfe21f31de2b122b02ddfd830e746d632413bec611b886a00018b359375b',w)
    checked(NEO/'advanced_codes.h','ca356a06d5a309aed70517e9c042f09780325f71170cfb2b09e2fcab2cd63092',w)
    (w/'planes.c').write_text(C)
    bin=BASE.parent/'toolchains/fpga-7fb51915/oss-cad-suite/bin' if WIN else Path('/opt/homebrew/bin')
    exe=w/('planes.exe' if WIN else 'planes')
    run(BASE.parent/'toolchains/llvm-mingw-20261215-ucrt-x86_64/bin/clang.exe' if WIN else '/usr/bin/clang','-O2','advanced_codes.c','planes.c','-o',exe)
    run(exe)
    if WIN:
        name='agnus_blitter_barrelshifter.v'
        checked(BASE/'lab46'/name,'643aaef9aa574d4476baa261ac3cef74294b352e92e74275a6c9065348f53e60',w)
        (w/'tb.sv').write_text(TB)
        run(bin/'iverilog.exe','-g2012','-s','tb','-o','sim','tb.sv',name)
        if 'PASS8192' not in run(bin/'vvp.exe','sim'):
            raise ValueError('RTL')
        return dict(pixels=32768,barrel=8192)
    root=Path.home()/'Development/AROS-Mac'
    checked(root/'apps/UltimateAROSMac/UltimateAROSMac.swift','621d277b37e0760d1f8992adf06c85b71eedfc9d957faab563787295e81c276a',w)
    checked(root/'tools/host-preflight/AROSHostPreflight.swift','3c8041e480c0c828d8f0c308a3365c3dc49a390b2d5f613ae285646ce4441159',w)
    run('/usr/bin/swiftc','AROSHostPreflight.swift','-o','host')
    if 'RESERVE_OK' not in run(w/'host'):
        raise ValueError('host reserve')
    run('/usr/bin/swiftc','-parse-as-library','-target','arm64-apple-macos13.0','-framework','SwiftUI','UltimateAROSMac.swift','-o','studio')
    if 'arm64' not in run('/usr/bin/file',w/'studio'):
        raise ValueError('architecture')
    return dict(pixels=32768,neon=True,aros='arm64 host build')

if __name__=='__main__' and not (BASE/'PAUSE').exists():
    report=dict(time=int(time.time()),ok=False)
    try:
        with tempfile.TemporaryDirectory(dir=BASE) as t:
            report.update(checks(Path(t)))
        report['ok']=True
    except Exception as e:
        report['error']=str(e)[:320]
        raise
    finally:
        tmp=BASE/'projects46.tmp'
        tmp.write_text(json.dumps(report))
        tmp.replace(BASE/'projects46.json')
        print(report)
