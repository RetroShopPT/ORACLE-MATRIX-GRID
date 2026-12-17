#!/usr/bin/env python3
"""Build a small optional Apple on-device LLM helper; no download or automatic OS settings changes."""
import fcntl, json, os, subprocess,tempfile
from olie import ROOT,STATE,HOME,guardian
from olie_local import HELPER
def main():
    HOME.mkdir(parents=True,exist_ok=True)
    with (STATE/"worker.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        g=guardian(False)
        if not g["allowed"]:raise SystemExit("Native helper build deferred: "+str(g["reasons"]))
        cache=STATE/"native-module-cache";cache.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=HOME) as d:
            exe=os.path.join(d,"olie-foundation")
            subprocess.run(["/usr/bin/swiftc","-parse-as-library","-Onone","-module-cache-path",str(cache),str(ROOT/"native/OLIEFoundation.swift"),"-o",exe],timeout=90,check=True)
            result=json.loads(subprocess.check_output([exe,"probe"],timeout=15,text=True).splitlines()[-1])
            os.replace(exe,HELPER)
            print(json.dumps(result,ensure_ascii=False))
if __name__=="__main__":main()
