import hashlib,subprocess,tempfile,itertools,json,os
from pathlib import Path
BASE=Path(__file__).resolve().parent
PINS={
'CleanUpStudio/Sources/CleanUpStudio/EjectPolicy.swift':'22353e5c80b41b73b26351842536a24d9624051111c19455625a6f5acc9febb6',
'MT32-Pi-Studio/Sources/MT32Studio/StudioPolicy.swift':'2b5646b378859a1952d98d117eb97413e0afe5e75375a3a0feb18881e25d2099'}
SWIFT=r"""
import Foundation
for i in 0..<32 {
    let path = (i&16)==0 ? "/Volumes/OLIE" : "/Volumes/OLIE/sub"
    let ok=EjectPolicy.eligible(isInternal:i&1 != 0, isLocal:i&2 != 0, isEjectable:i&4 != 0, path:path, busy:i&8 != 0)
    print(ok ? 1 : 0)
}
for i in 0..<16 {
    let name=[".DS_Store","._index","readme","DS_Store"][i&3]
    let path="Dir/"+name
    let ok=StudioPolicy.isFinderCandidate(name:name,regular:i&4 != 0,relativePath:path,protected:i&8 != 0 ? [path.uppercased()] : [])
    print(ok ? 1 : 0)
}
"""
def expected():
    return [int(i==6) for i in range(32)]+[int(i in (4,5)) for i in range(16)]

def project_rows():
    with tempfile.TemporaryDirectory() as t:
        w=Path(t)
        for name,pin in PINS.items():
            raw=(Path.home()/'Developer'/name).read_bytes()
            if hashlib.sha256(raw).hexdigest()!=pin:
                raise ValueError('review project change '+name)
            (w/Path(name).name).write_bytes(raw)
        (w/'main.swift').write_text(SWIFT)
        subprocess.run(['/usr/bin/swiftc','EjectPolicy.swift','StudioPolicy.swift','main.swift','-o','check'],cwd=w,timeout=90,check=True)
        rows=list(map(int,subprocess.check_output([w/'check'],cwd=w,timeout=10).split()))
        if rows!=expected():
            raise ValueError('project mismatch')
        return rows

def project_prompt(i):
    if i<32:
        return 'CleanUpStudio eject eligibility. Require external local ejectable idle volume directly under /Volumes. Internal=%d local=%d ejectable=%d busy=%d nested=%d. Eligible (1/0)?'%tuple(i>>k&1 for k in range(5))
    name=['.DS_Store','._index','readme','DS_Store'][i&3]
    return f'MT32-Pi Studio: only unprotected regular .DS_Store or ._ prefix files qualify. Name={name} regular={i>>2&1} protected={i>>3&1}. Candidate (1/0)?'

if __name__=='__main__':
    print('Swift checks',len(project_rows()))
