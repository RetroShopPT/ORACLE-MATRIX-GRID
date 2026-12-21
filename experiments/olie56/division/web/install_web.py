from patch_web import *
import json,os,sys,tempfile
def digest(b):return hashlib.sha256(b).hexdigest()
def write(path,data):
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:f.write(data)
    os.replace(f.name,path)
def main():
    report=json.loads((HERE/'web-test.json').read_text('utf8'))
    old=GATEWAY.read_bytes()
    if sys.argv[1:]==['rollback']:
        backup=BACKUP.read_bytes()
        if old!=candidate(backup):raise ValueError('intervening edit')
        write(GATEWAY,backup)
        print('restored original on disk')
        return
    new=candidate(old)
    if digest(old)!=report['before_sha256'] or digest(new)!=report['after_sha256'] or report['full_requests']!=22:
        raise ValueError('test evidence mismatch')
    files=[('morpheus_div_web.py','wrapper_sha256'),('olie-div-web-policy.sha256','policy_sha256')]
    for name,key in files:
        if digest((HERE/name).read_bytes())!=report[key] or (GATEWAY.parent/name).exists():
            raise ValueError('wrapper or policy mismatch')
    if BACKUP.exists() or any((ROOT/d).exists() for d in ('PAUSE','olie-technical-v21/PAUSE','olie53/PAUSE')):
        raise ValueError('paused or backup exists')
    with BACKUP.open('xb') as f:f.write(old)
    for name,key in files:
        with (GATEWAY.parent/name).open('xb') as f:f.write((HERE/name).read_bytes())
    if GATEWAY.read_bytes()!=old:raise ValueError('intervening edit')
    write(GATEWAY,new)
    print('installed on disk; running service unchanged',digest(new))
if __name__=='__main__':main()
