"""Trusted fixtures only: validate answers, never run model output."""
import argparse,json,os,pathlib,subprocess,sys,tempfile
from curriculum import rows,audit
def validate(root):
    data=rows(); result={}
    tools=root/"toolchains"
    gcc=tools/"gcc-3c693050"/"mingw64"/"bin"
    fpga=tools/"fpga-7fb51915"/"oss-cad-suite"/"bin"
    llvm=tools/"llvm-mingw-20261215-ucrt-x86_64"/"bin"
    def run(args,p,bin=None):
        env=dict(os.environ)
        if bin:env["PATH"]=str(bin)+os.pathsep+env.get("PATH","")
        if bin==fpga:
            env["PATH"]=str(fpga.parent/"lib")+os.pathsep+env["PATH"]
            env["YOSYSHQ_ROOT"]=str(fpga.parent)+os.sep
        return subprocess.check_output([str(x) for x in args],cwd=p,text=True,timeout=30,env=env,stderr=subprocess.STDOUT)
    with tempfile.TemporaryDirectory(prefix="olie-proof-",dir=root/"olie-technical-v2") as tmp:
        p=pathlib.Path(tmp)
        for domain in ("C++","Python","ARM64","Verilog","FPGA"):
            group=[r for r in data if r["domain"]==domain];a=[r["a"] for r in group];b=[r["b"] for r in group];expected=[int(r["answer"]) for r in group]
            try:
                if domain=="C++":
                    f=p/"proof.cpp";f.write_text("#include <iostream>\nint main(){\n"+"\n".join(f"std::cout << (({x}u ^ {y}u)&255u) << '\\n';" for x,y in zip(a,b))+"\n}")
                    exe=p/"proof.exe";run([gcc/"g++.exe",f,"-std=c++17","-o",exe],p,gcc);actual=list(map(int,run([exe],p,gcc).split()))
                elif domain=="Python":
                    f=p/"proof.py";f.write_text("\n".join(f"print(({x} * 3 + {y}) % 97)" for x,y in zip(a,b)));actual=list(map(int,run([sys.executable,"-B",f],p).split()))
                elif domain=="ARM64":
                    f=p/"proof.s";f.write_text(".text\n"+"\n".join(f"mov w0, #{x}\nmov w1, #{y}\nadd w2, w0, w1\nlsl w2, w2, #1" for x,y in zip(a,b))+"\n")
                    run([llvm/"clang.exe","--target=aarch64-none-elf","-c",f,"-o",p/"proof.o"],p,llvm)
                    result[domain]={"status":"assembled_only","cases":len(group),"note":"numeric reference unit-tested; no native execution"};continue
                else:
                    f=p/"proof.v";body=""
                    if domain=="Verilog":
                        body="\n".join(f"a=8'd{x}; b=8'd{y}; #1; $display(\"%0d\",z);" for x,y in zip(a,b))
                        f.write_text("module tb; reg [7:0] a,b; wire [7:0] z=a+b; initial begin\n"+body+"\n$finish; end endmodule")
                    else:
                        body="\n".join(f"q=8'd{x}; d=8'd{y}; repeat(3) begin #1 clk=1; #1 clk=0; end $display(\"%0d\",q);" for x,y in zip(a,b))
                        f.write_text("module tb; reg clk=0; reg [7:0] q,d; always @(posedge clk) q<=q+d; initial begin\n"+body+"\n$finish; end endmodule")
                    run([fpga/"iverilog.exe","-o",p/"proof.vvp",f],p,fpga);actual=[int(x) for x in run([fpga/"vvp.exe",p/"proof.vvp"],p,fpga).splitlines() if x.strip().isdigit()]
                    if domain=="FPGA":
                        f=p/"synth.v";f.write_text("module accum(input clk,input [7:0] d,output reg [7:0] q); always @(posedge clk) q<=q+d; endmodule")
                        run([fpga/"yosys.exe","-Q","-T","-p","read_verilog synth.v; synth -top accum; check -assert"],p,fpga)
                result[domain]={"status":"passed" if actual==expected else "mismatch","cases":len(group)}
            except (OSError,ValueError,subprocess.SubprocessError) as e:result[domain]={"status":"unavailable_or_failed","reason":type(e).__name__}
    return {"dataset_sha256":audit(data),"toolchain":result,"model_output_executed":False}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--root",type=pathlib.Path,required=True);a=p.parse_args()
    print("PROOF "+json.dumps(validate(a.root.resolve())))
