from pathlib import Path
import plistlib,os,subprocess
base=Path(__file__).resolve().parent
name='pt.retrobyte.olie47.mlx'
p=Path.home()/'Library/LaunchAgents'/(name+'.plist')
with p.open('xb') as f:
    plistlib.dump(dict(Label=name,ProgramArguments=[str(Path.home()/'.local/share/oracle-mlx/venv/bin/python'),'-B',str(base/'mac47.py')],StartInterval=21600,RunAtLoad=True,ProcessType='Background',Nice=10,StandardErrorPath=str(base/'mac47.err')),f)
subprocess.run(['launchctl','bootstrap','gui/'+str(os.getuid()),str(p)],check=True)
