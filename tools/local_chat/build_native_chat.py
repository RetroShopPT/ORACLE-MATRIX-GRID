"""Install separately named native SwiftUI chat; runtime selected explicitly."""
import argparse,pathlib,plistlib,shutil,subprocess,sys,tempfile,time
P=pathlib.Path
def main():
    a=argparse.ArgumentParser();a.add_argument("--runtime",type=P);a.add_argument("--candidate",action="store_true");args=a.parse_args()
    here=P(__file__).resolve().parent
    runtime=(args.runtime or here.parents[1]).expanduser().resolve(strict=True)
    target=P.home()/"Applications"/("ORACLE Chat Studio 0.1.3.app" if args.candidate else "ORACLE Chat Studio.app")
    if target.exists() or target.is_symlink():raise SystemExit("Existing app preserved")
    if shutil.disk_usage(target.parent).free<26*1024**3:raise SystemExit("Disk headroom below 26 GiB")
    sys.path.insert(0,str(runtime))
    from monitor import snapshot
    from build_guard import runtime_ok
    gate=snapshot()["host"]["compilation_gate"]
    if gate["status"]!="eligible_for_review":raise SystemExit("ORACLE build guard blocked: "+str(gate["reasons"]))
    baseline=gate["metrics"]["swap_mib"]
    with tempfile.TemporaryDirectory(prefix="oracle-native-chat-",dir=target.parent) as tmp:
        app=P(tmp)/target.name;exe=app/"Contents/MacOS/OracleChat";exe.parent.mkdir(parents=True)
        res=app/"Contents/Resources";res.mkdir()
        shutil.copyfile(here/"assets/OracleStudio.icns",res/"OracleStudio.icns")
        process=subprocess.Popen(["/usr/bin/swiftc","-swift-version","5","-j","1","-parse-as-library",str(here/"NativeChatStudio.swift"),"-o",str(exe)])
        deadline=time.monotonic()+120
        while process.poll() is None:
            time.sleep(2)
            if time.monotonic()>deadline or not runtime_ok(baseline) or shutil.disk_usage(target.parent).free<25*1024**3:
                process.terminate();process.wait(timeout=10);raise SystemExit("Build guard stopped this compilation")
        if process.returncode:raise SystemExit("swiftc failed")
        with (app/"Contents/Info.plist").open("wb") as f:
            plistlib.dump({"CFBundleExecutable":exe.name,"CFBundleIdentifier":("org.oraclegrid.chatstudio.native.candidate.v013" if args.candidate else "org.oraclegrid.chatstudio.native"),"CFBundleName":"ORACLE Chat Studio","CFBundleDisplayName":"ORACLE Chat Studio","CFBundleVersion":"4","CFBundleShortVersionString":"0.1.3","CFBundleIconFile":"OracleStudio.icns","CFBundlePackageType":"APPL","NSHighResolutionCapable":True,"OraclePython":sys.executable,"OracleBridge":str(here/"native_chat_bridge.py"),"OracleRuntime":str(runtime)},f)
        subprocess.run(["/usr/bin/codesign","--force","--sign","-",str(app)],check=True)
        subprocess.run(["/usr/bin/codesign","--verify","--strict",str(app)],check=True)
        subprocess.run([str(exe),"--self-check"],check=True,timeout=30)
        app.rename(target)
    print("Created:",target)
if __name__=="__main__":main()
