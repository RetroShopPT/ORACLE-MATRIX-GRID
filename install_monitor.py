#!/usr/bin/env python3
"""Create an explicitly requested per-user, observe-only LaunchAgent plist."""
import argparse, plistlib, subprocess, sys
from pathlib import Path
from orchestrator import ROOT

LABEL="org.oraclegrid.community.monitor"
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--drive",type=Path)
    a=p.parse_args()
    plist=Path.home()/"Library/LaunchAgents"/(LABEL+".plist")
    if plist.exists(): raise SystemExit("LaunchAgent already exists; review it before replacing")
    args=[sys.executable,str(ROOT/"monitor.py")]
    if a.drive: args+=["--drive",str(a.drive)]
    payload={"Label":LABEL,"ProgramArguments":args,"WorkingDirectory":str(ROOT),"RunAtLoad":True,"StartInterval":900,"ProcessType":"Background","EnvironmentVariables":{"PATH":"/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin"}}
    plist.parent.mkdir(parents=True,exist_ok=True)
    with plist.open("xb") as f: plistlib.dump(payload,f)
    subprocess.run(["/usr/bin/plutil","-lint",str(plist)],check=True)
    print(plist)
if __name__=="__main__": main()

