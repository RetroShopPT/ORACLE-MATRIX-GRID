from pathlib import Path
import plistlib,sys,os,subprocess
base=Path(__file__).resolve().parent
name='pt.retrobyte.olie45.checks'
p=Path.home()/'Library/LaunchAgents'/(name+'.plist')
with p.open('xb') as f:
    plistlib.dump(dict(Label=name,ProgramArguments=[sys.executable,'-B',str(base/'mac45.py')],
        RunAtLoad=True,StartInterval=3600,ProcessType='Background',Nice=10,
        StandardErrorPath=str(base/'mac45.err')),f)
subprocess.run(['launchctl','bootstrap','gui/'+str(os.getuid()),str(p)],check=True)
