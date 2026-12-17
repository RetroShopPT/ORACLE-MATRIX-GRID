"""Local deterministic cross-language saturation checks; no generated code is executed."""
import argparse, fcntl, json, shutil, subprocess, tempfile, time
from pathlib import Path
from orchestrator import ROOT, atomic
from olie import guardian
from mlx_lm_runtime import gate_wait
from mlx_runtime import HOME, sufficient
REPORT=HOME/"technology-checks.json"
FIX=ROOT/"technology_fixtures"
LANGUAGES=("ARM64","NEON","C++","Swift","Metal","Verilog","VHDL")
def run():
    rows={}
    if not sufficient(128*1024**2):return {"status":"deferred_disk"}
    gate=gate_wait()
    if not gate["allowed"]:return {"status":"deferred","reasons":gate["reasons"]}
    with (ROOT/"state"/"worker.lock").open("a") as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return {"status":"worker_busy"}
        with tempfile.TemporaryDirectory(prefix="tech-",dir=HOME) as t:
            p=Path(t)
            def stage(langs,tools,commands):
                def setrows(row):
                    for lang in langs:rows[lang]=dict(row)
                missing=[x for x in tools if not shutil.which(x)]
                if missing:return setrows({"status":"tool_unavailable","missing":missing})
                g=guardian(True)
                if not g["allowed"] or not sufficient(64*1024**2):return setrows({"status":"deferred","reasons":g["reasons"]})
                start=time.monotonic()
                try:
                    for command in commands:
                        r=subprocess.run(command,cwd=p,capture_output=True,text=True,timeout=60)
                        if r.returncode:return setrows({"status":"failed","tool":command[0],"exit_code":r.returncode,"diagnostic":(r.stderr+r.stdout)[-1500:]})
                    for lang in langs:
                        marker=lang+" PASS 65536"
                        if any(line == marker or line.endswith("(report note): "+marker) for line in r.stdout.splitlines()):rows[lang]={"status":"validated","pairs":65536,"stage_seconds":round(time.monotonic()-start,3)}
                        else:rows[lang]={"status":"missing_evidence","diagnostic":r.stdout[-500:]}
                except (OSError,subprocess.TimeoutExpired) as e:setrows({"status":"failed","diagnostic":str(e)})
            stage(("ARM64","NEON","C++"),["clang++"],[["clang++","-O2","-std=c++17",str(FIX/"sat.cpp"),str(FIX/"sat.s"),"-o","native"],["./native"]])
            stage(("Swift",),["swiftc"],[["swiftc","-O",str(FIX/"sat.swift"),"-o","swiftcheck"],["./swiftcheck"]])
            stage(("Metal",),["swiftc"],[["swiftc","-O",str(FIX/"metal.swift"),"-o","metalcheck"],["./metalcheck"]])
            stage(("Verilog",),["iverilog","vvp"],[["iverilog","-g2012","-o","sim",str(FIX/"sat.v")],["vvp","sim"]])
            from ghdl_isolated import TARGET, SHA
            ghdl="ghdl"
            try:
                install=json.loads((HOME/"ghdl-install.json").read_text())
                if install.get("sha256")==SHA and (TARGET/"bin"/"ghdl").is_file():ghdl=str(TARGET/"bin"/"ghdl")
            except (OSError,ValueError):pass
            stage(("VHDL",),[ghdl],[[ghdl,"-a","--std=08",str(FIX/"sat.vhd")],[ghdl,"-e","--std=08","sat_tb"],[ghdl,"-r","--std=08","sat_tb","--assert-level=error"]])
    d={"status":"completed","result":rows,"scope":"unsigned 8-bit saturation (and wrap except ARM64); exhaustive operand pairs; not performance or hardware validation","observed_at":__import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(),"private_code_used":False}
    atomic(REPORT,json.dumps(d,indent=2)+"\n");return d
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("command",choices=["run","status"]);a=p.parse_args(argv)
    print(json.dumps(run() if a.command=="run" else json.loads(REPORT.read_text()) if REPORT.is_file() else {"status":"not_observed"},indent=2))
if __name__=="__main__":main()
