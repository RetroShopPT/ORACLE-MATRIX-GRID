import os,plistlib,sys,subprocess
from pathlib import Path
base=Path(__file__).resolve().parent
name='pt.retrobyte.olie46.checks'
p=Path.home()/'Library/LaunchAgents'/(name+'.plist')
with p.open('xb') as f:
    plistlib.dump(dict(Label=name,ProgramArguments=[sys.executable,'-B',str(base/'jobs46.py')],
        StartInterval=3600,RunAtLoad=True,ProcessType='Background',Nice=10,
        StandardErrorPath=str(base/'checks46.err')),f)
subprocess.run(['launchctl','bootstrap','gui/'+str(os.getuid()),str(p)],check=True)
