"""Experimental native bundles; exclusive ORACLE lease, no stable replacement."""
import argparse, fcntl, os, json, plistlib, shutil, subprocess, sys, tempfile
from pathlib import Path
ROOT=Path(os.environ.get("ORACLE_STUDIO_ROOT",str(Path.home()/"Developer/ORACLE-MATRIX-GRID"))).resolve()
sys.path.insert(0,str(ROOT))
from monitor import snapshot
from scheduler import lease_ok, disk_floor_ok, bounded_run
from build_guard import runtime_ok, HEADROOM_GIB
from resource_policy import local_policy
from orchestrator import MIN_FREE_GIB
STATE=ROOT/"state"
REPO=os.environ.get("ORACLE_STUDIO_REPO","RetroShopPT/ORACLE-MATRIX-GRID")
APPS=(("ORACLE Studio 1.0.6 Evolution.app","com.retroshoppt.oracle.studio.evolution","ORACLE Studio","1.0.6"),)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--session",required=True);a=p.parse_args()
    def eligible():return lease_ok(STATE,REPO,a.session,exclusive=True)
    if not eligible():raise SystemExit("Exclusive ORACLE reservation required")
    with (STATE/"worker.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        current=snapshot()["host"]["compilation_gate"]
        if current["status"]!="eligible_for_review":raise SystemExit("Build gate blocked: "+str(current["reasons"]))
        baseline=current["metrics"]["swap_mib"]
        floor=MIN_FREE_GIB+HEADROOM_GIB
        def guard():return eligible() and local_policy()["allowed"] and runtime_ok(baseline) and disk_floor_ok(ROOT,floor)
        if not guard():raise SystemExit("Resource guard blocked")
        if any((STATE/name).exists() or (STATE/name).is_symlink() for name,_,_,_ in APPS):raise SystemExit("Existing candidates preserved")
        with tempfile.TemporaryDirectory(prefix="studio-ds03-",dir=STATE) as folder:
            stage=Path(folder);bin=stage/"ORACLEStudio"
            r=bounded_run(["/usr/bin/swiftc","-Onone","-module-cache-path",str(STATE/"native-module-cache"),str(Path(__file__).with_name("StudioControlCenter.swift")),"-o",str(bin)],ROOT,STATE/"studio-ds03-build.log",120,disk_floor=floor,resource_check=guard)
            if r["exit_code"]!=0:raise SystemExit("Swift build not validated: "+str(r))
            for name,bundle,display,version in APPS:
                if not guard():raise SystemExit("Resource gate")
                app=stage/name; exe=app/"Contents/MacOS/ORACLEStudio";exe.parent.mkdir(parents=True);shutil.copy2(bin,exe)
                info={"CFBundleIdentifier":bundle,"CFBundleName":display,"CFBundleDisplayName":display,"CFBundleExecutable":exe.name,"CFBundlePackageType":"APPL","CFBundleShortVersionString":version,"CFBundleVersion":"1","LSMinimumSystemVersion":"13.0","NSHighResolutionCapable":True,"OracleStatePath":str(STATE)}
                with (app/"Contents/Info.plist").open("wb") as f:plistlib.dump(info,f)
                subprocess.run(["/usr/bin/codesign","--force","--sign","-",str(app)],check=True,timeout=20)
                subprocess.run(["/usr/bin/codesign","--verify","--strict",str(app)],check=True,timeout=20)
                subprocess.run([str(exe),"--self-check"],check=True,timeout=10)
            if not guard():raise SystemExit("Resource gate")
            for name,_,_,_ in APPS:(stage/name).rename(STATE/name)
        print(json.dumps({"bundles":[x[0] for x in APPS],"status":"compiled_signed_self_checked_not_released"}))
if __name__=="__main__":main()
