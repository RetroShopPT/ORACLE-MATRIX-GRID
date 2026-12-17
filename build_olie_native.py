#!/usr/bin/env python3
"""Build a guarded native OLIE helper, preserving the previous executable until validated."""
import fcntl,json,os,subprocess,tempfile
from olie import ROOT,STATE,HOME,HELPER,guardian

def main():
    HOME.mkdir(parents=True,exist_ok=True)
    with (STATE/"worker.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        gate=guardian(False)
        if not gate["allowed"]:raise SystemExit("Native build blocked: "+str(gate["reasons"]))
        cache=STATE/"native-module-cache";cache.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=HOME) as d:
            exe=os.path.join(d,"olie-native")
            subprocess.run(["/usr/bin/swiftc","-O","-module-cache-path",str(cache),str(ROOT/"native/OLIENative.swift"),"-o",exe],timeout=90,check=True)
            result=subprocess.check_output([exe,"probe"],timeout=15,text=True)
            json.loads(result.splitlines()[-1])
            os.replace(exe,HELPER)
            print(result)
if __name__=="__main__":main()
