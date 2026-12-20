import os,plistlib,sys,subprocess
from pathlib import Path
base=Path(__file__).resolve().parent
name='pt.retrobyte.olie43.irq'
p=Path.home()/'Library/LaunchAgents'/(name+'.plist')
with p.open('xb') as f:
    plistlib.dump(dict(Label=name,ProgramArguments=[sys.executable,'-B',str(base/'irq43.py')],
        StartInterval=3600,RunAtLoad=True,ProcessType='Background',Nice=10,
        StandardErrorPath=str(base/'irq.err')),f)
subprocess.run(['launchctl','bootstrap','gui/'+str(os.getuid()),str(p)],check=True)
