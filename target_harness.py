"""Native, GPU and HDL harnesses for normalized model snippets, independent byte vectors."""
import json,re
from pathlib import Path
from target_curriculum import normalize,expected
from scheduler import bounded_run
from mlx_runtime import sufficient,HOME
from orchestrator import MIN_FREE_GIB
from ghdl_isolated import TARGET,SHA
def run_cases(lang,cases,p):
    if not cases:return {"status":"no_candidates","passed":[],"total":0}
    if len(cases)>12 or not sufficient(64*1024**2):return {"status":"deferred","passed":[],"total":len(cases)}
    p.mkdir(exist_ok=True)
    expressions=[normalize(lang,x[0]) for x in cases]
    gold=bytes(expected(spec,a,b) for _,spec in cases for a in range(256) for b in range(256))
    (p/"golden.bin").write_bytes(gold)
    count=len(cases)
    if lang in ("ARM64","NEON"):
        funcs=[];names=[]
        for i,expr in enumerate(expressions):
            name="f"+str(i);names.append(name)
            if lang=="ARM64":funcs.append(f'extern "C" unsigned {name}(unsigned,unsigned);')
            else:funcs.append(f'uint8x16_t {name}(uint8x16_t x,uint8x16_t y){{return {expr};}}')
        if lang=="ARM64":
            asm=".text\n"+"\n".join(f".globl _{n}\n.p2align 2\n_{n}:\n  {e}\n  ret" for n,e in zip(names,expressions))+"\n";(p/"generated.s").write_text(asm)
            body="for(unsigned x=0;x<256;x++)for(unsigned y=0;y<256;y++)if((f[k](x,y)&255u)!=gold[k*65536+x*256+y])ok=false;"
            typ="unsigned (*f[])(unsigned,unsigned)"
        else:
            body="for(unsigned x=0;x<256;x++)for(unsigned y=0;y<256;y+=16){uint8_t b[16],v[16];for(unsigned j=0;j<16;j++)b[j]=y+j;vst1q_u8(v,f[k](vdupq_n_u8(x),vld1q_u8(b)));for(unsigned j=0;j<16;j++)if(v[j]!=gold[k*65536+x*256+y+j])ok=false;}"
            typ="uint8x16_t (*f[])(uint8x16_t,uint8x16_t)"
        source='#include <arm_neon.h>\n#include <cstdio>\n#include <cstdint>\n#include <vector>\n'+ "\n".join(funcs)+f'\nint main(){{std::vector<uint8_t> gold({count}*65536);FILE* file=fopen("golden.bin","rb");if(!file)return 1;if(fread(gold.data(),1,gold.size(),file)!=gold.size())return 2;fclose(file);{typ}={{{",".join(names)}}};for(unsigned k=0;k<{count};k++){{bool ok=true;{body}printf("RESULT %u %u\\n",k,ok?1:0);}}}}'
        (p/"test.cpp").write_text(source)
        commands=[["clang++","-O2","-std=c++17","test.cpp",*(["generated.s"] if lang=="ARM64" else []),"-o","test"],["./test"]]
    elif lang=="Metal":
        kernels="\n".join(f"kernel void f{i}(device uint* out [[buffer(0)]], uint id [[thread_position_in_grid]]) {{ uint x=id>>8;uint y=id&255u;out[id]=({expr})&255u; }}" for i,expr in enumerate(expressions))
        source='''import Foundation
import Metal
let expected=try Data(contentsOf:URL(fileURLWithPath:"golden.bin"))
let device=MTLCreateSystemDefaultDevice()!
let lib=try device.makeLibrary(source:"""
#include <metal_stdlib>
using namespace metal;
''' +kernels+ '''
""",options:nil)
let queue=device.makeCommandQueue()!
let buf=device.makeBuffer(length:65536*4,options:.storageModeShared)!
for k in 0..<COUNT {
 let pipe=try device.makeComputePipelineState(function:lib.makeFunction(name:"f"+String(k))!)
 let cmd=queue.makeCommandBuffer()!;let enc=cmd.makeComputeCommandEncoder()!
 enc.setComputePipelineState(pipe);enc.setBuffer(buf,offset:0,index:0)
 enc.dispatchThreads(MTLSize(width:65536,height:1,depth:1),threadsPerThreadgroup:MTLSize(width:min(256,pipe.maxTotalThreadsPerThreadgroup),height:1,depth:1))
 enc.endEncoding();cmd.commit();cmd.waitUntilCompleted()
 guard cmd.status == .completed else {exit(2)}
 let out=buf.contents().bindMemory(to:UInt32.self,capacity:65536)
 var ok=true
 for i in 0..<65536 {if out[i] != UInt32(expected[k*65536+i]) {ok=false}}
 print("RESULT "+String(k)+" "+(ok ? "1":"0"))
}
'''
        (p/"test.swift").write_text(source.replace("COUNT",str(count)))
        commands=[["swiftc","-O","test.swift","-o","test"],["./test"]]
    elif lang=="VHDL":
        (p/"golden.txt").write_text("\n".join(map(str,gold))+"\n")
        funcs="\n".join(f"function f{i}(x,y:unsigned(7 downto 0)) return unsigned is begin return {expr}; end;" for i,expr in enumerate(expressions))
        choice="\n".join(f"when {i} => actual:=f{i}(x,y);" for i in range(count))
        source=f"""library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use std.textio.all;
entity tb is end;
architecture test of tb is
{funcs}
begin
process
file golden:text open read_mode is "golden.txt";
variable linebuf:line;variable ref:integer;variable x,y,actual:unsigned(7 downto 0);variable ok:boolean;
begin
for k in 0 to {count-1} loop
ok:=true;
for a in 0 to 255 loop for b in 0 to 255 loop
x:=to_unsigned(a,8);y:=to_unsigned(b,8);
case k is {choice} when others => actual:=(others=>'0');end case;
readline(golden,linebuf);read(linebuf,ref);
if to_integer(actual)/=ref then ok:=false;end if;
end loop;end loop;
if ok then report "RESULT "&integer'image(k)&" 1";else report "RESULT "&integer'image(k)&" 0";end if;
end loop;
std.env.stop;wait;
end process;end;
"""
        (p/"test.vhd").write_text(source)
        ghdl="ghdl"
        try:
            if json.loads((HOME/"ghdl-install.json").read_text()).get("sha256")==SHA and (TARGET/"bin"/"ghdl").is_file():ghdl=str(TARGET/"bin"/"ghdl")
        except (OSError,ValueError):pass
        commands=[[ghdl,"-a","--std=08","test.vhd"],[ghdl,"-e","--std=08","tb"],[ghdl,"-r","--std=08","tb","--assert-level=error"]]
    else:raise ValueError("language")
    for i,cmd in enumerate(commands):
        log=p/f"stage-{i}.log"
        try:r=bounded_run(cmd,p,log,60,disk_floor=MIN_FREE_GIB)
        except OSError:return {"status":"tool_unavailable","total":count,"passed":[]}
        if r["exit_code"]!=0:return {"status":"failed","total":count,"passed":[],"stage":i,"exit_code":r["exit_code"],"diagnostic":log.read_text()[-700:]}
    rows={}
    for line in log.read_text().splitlines():
        m=re.search(r"(?:^|\(report note\): )RESULT (\d+) ([01])$",line)
        if m:rows[int(m[1])]=m[2]=="1"
    if set(rows)!=set(range(count)):return {"status":"missing_evidence","total":count,"passed":[]}
    return {"status":"validated","total":count,"passed":[rows[i] for i in range(count)],"pairs_per_case":65536,"independent_golden":True}
