from pathlib import Path
import plistlib,sys,os,subprocess
base=Path(__file__).resolve().parent
name='pt.retrobyte.olie44.sync'
p=Path.home()/'Library/LaunchAgents'/(name+'.plist')
with p.open('xb') as f:
    plistlib.dump(dict(Label=name,ProgramArguments=[sys.executable,'-B',str(base/'sync44.py')],
        KeepAlive=True,ThrottleInterval=120,ProcessType='Background',Nice=10,
        StandardErrorPath=str(base/'sync44.err')),f)
subprocess.run(['launchctl','bootstrap','gui/'+str(os.getuid()),str(p)],check=True)
