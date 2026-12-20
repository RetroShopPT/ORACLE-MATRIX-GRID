from pathlib import Path
import subprocess,sys,os
root=Path(__file__).resolve().parent
if __name__=='__main__' and not (root/'PAUSE').exists():
    if os.name=='nt' and (root.parent/'olie-specialist-c68k-arm64-v1/PAUSE').exists():
        sys.exit(0)
    failures=[]
    for script in ('check46.py','projects46.py'):
        try:
            subprocess.run([sys.executable,'-B',str(root/script)],timeout=240,check=True)
        except subprocess.SubprocessError:
            failures.append(script)
    if failures:
        sys.exit(str(failures))
