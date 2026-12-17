"""Build the separate Studio candidate with the existing ORACLE resource guard."""
import argparse, fcntl, json, plistlib, subprocess, tempfile, shutil
from orchestrator import ROOT, MIN_FREE_GIB
from monitor import snapshot
from scheduler import lease_ok, disk_floor_ok, bounded_run
STATE=ROOT/"state"
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--session",required=True);a=p.parse_args()
    if not lease_ok(STATE,"RetroShopPT/ORACLE-MATRIX-GRID",a.session,exclusive=True):
        raise SystemExit("Exclusive ORACLE reservation required")
    h=snapshot()
    if h["host"]["gate"]["heavy_builds"]=="blocked" or h["host"]["load_1m"]>=h["host"]["logical_cores"]*0.5 or not disk_floor_ok(ROOT,MIN_FREE_GIB+0.1):
        raise SystemExit("Resource gate blocked")
    dst=STATE/"ORACLE Studio Control Center 1.0.4.app"
    if dst.exists():raise SystemExit("Studio candidate exists; preserve it")
    with (STATE/"worker.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with tempfile.TemporaryDirectory(prefix="studio-build-",dir=STATE) as folder:
            stage=__import__("pathlib").Path(folder)/dst.name
            exe=stage/"Contents/MacOS/ORACLEStudio";exe.parent.mkdir(parents=True)
            result=bounded_run(["/usr/bin/swiftc","-Onone","-module-cache-path",str(STATE/"native-module-cache"),str(ROOT/"native/StudioControlCenter.swift"),"-o",str(exe)],ROOT,STATE/"studio-build.log",90,disk_floor=MIN_FREE_GIB)
            if result["exit_code"]!=0:raise SystemExit(f"Studio compile failed: {result}")
            info={"CFBundleIdentifier":"org.oraclegrid.community.studio","CFBundleName":"ORACLE Studio","CFBundleDisplayName":"ORACLE Studio","CFBundleExecutable":exe.name,"CFBundlePackageType":"APPL","CFBundleShortVersionString":"1.0.4","CFBundleVersion":"5","LSMinimumSystemVersion":"13.0","NSHighResolutionCapable":True}
            # No icon asset has been supplied; never replace the existing bundles' icons.
            with (stage/"Contents/Info.plist").open("wb") as f:plistlib.dump(info,f)
            subprocess.run(["/usr/bin/codesign","--force","--sign","-",str(stage)],check=True,timeout=20)
            subprocess.run(["/usr/bin/codesign","--verify","--strict",str(stage)],check=True,timeout=20)
            subprocess.run([str(exe),"--self-check"],check=True,timeout=10)
            if not disk_floor_ok(ROOT,MIN_FREE_GIB):raise SystemExit("Disk floor")
            stage.rename(dst)
        print(json.dumps({"bundle":str(dst),"free_gib":round(shutil.disk_usage(ROOT).free/1024**3,2),"validation":"compiled, signed, snapshot self-check passed"}))
if __name__=="__main__":main()
