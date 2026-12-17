#!/usr/bin/env python3
"""Build a small, read-only native ORACLE Control Center candidate; no project build dispatch."""
import json,os,plistlib,shutil,subprocess,sys,fcntl
from pathlib import Path
from orchestrator import ROOT
from monitor import snapshot
STATE=ROOT/"state"; SRC=ROOT/"native/ControlCenter.swift"
def main():
    # A bounded, single-file internal utility is not a heavy project build. Do not relax the general gate.
    h=snapshot()
    if h["host"]["free_gib"]<25 or h["host"]["load_1m"]>=h["host"]["logical_cores"]*0.5 or h["host"]["swap_used_mib"] is None or h["host"]["swap_used_mib"]>=2048 or h["build_processes"] or not h["process_observation"]:
        raise SystemExit("Lightweight app build resource check failed")
    import sqlite3
    db=sqlite3.connect((STATE/"oracle.sqlite3").resolve().as_uri()+"?mode=ro",uri=True,timeout=3)
    try:
        if db.execute("SELECT COUNT(*) FROM leases").fetchone()[0]: raise SystemExit("Project reservation active")
    finally: db.close()
    platform="--platform" in sys.argv
    source=ROOT/"native/PlatformControlCenter.swift" if platform else SRC
    dst=STATE/("ORACLE Platform Control Center.app" if platform else "ORACLE Control Center.app"); exe=dst/"Contents/MacOS/ORACLEControlCenter"
    if dst.exists(): raise SystemExit("Existing app bundle; preserve it and use a reviewed new build path")
    with (STATE/"worker.lock").open("a") as lock:
        try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: raise SystemExit("ORACLE worker active")
        exe.parent.mkdir(parents=True)
        cache=STATE/"native-module-cache"; cache.mkdir(exist_ok=True)
        subprocess.run(["/usr/bin/swiftc","-Onone","-module-cache-path",str(cache),str(source),"-o",str(exe)],check=True,timeout=90)
        payload={"CFBundleIdentifier":("org.oraclegrid.community.platformcontrolcenter" if platform else "org.oraclegrid.community.controlcenter"),"CFBundleName":"ORACLE Control Center","CFBundleDisplayName":"ORACLE Control Center","CFBundleExecutable":exe.name,"CFBundlePackageType":"APPL","CFBundleShortVersionString":"1.0.0","CFBundleVersion":"1","LSMinimumSystemVersion":"13.0","NSHighResolutionCapable":True}
        with (dst/"Contents/Info.plist").open("wb") as f: plistlib.dump(payload,f)
        subprocess.run(["/usr/bin/codesign","--force","--sign","-",str(dst)],check=True,timeout=20)
        subprocess.run(["/usr/bin/codesign","--verify","--strict",str(dst)],check=True,timeout=20)
        subprocess.run([str(exe),"--self-check"],check=True,timeout=10)
        print(json.dumps({"bundle":str(dst),"binary_bytes":exe.stat().st_size,"free_gib_after":round(shutil.disk_usage(Path.home()).free/1024**3,2),"validation":"compiled, ad-hoc signed, signature verified, self-check passed; visual UI not tested"}))
if __name__=="__main__": main()

