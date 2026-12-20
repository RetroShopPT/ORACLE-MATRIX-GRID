"""Install the BBS stylesheet on the existing Open WebUI installation."""
import os
import shutil
import sys
import time
from pathlib import Path

root = Path(sys.argv[1]).resolve(strict=True)
css, index = root / 'static/custom.css', root / 'frontend/index.html'
theme = Path(__file__).with_name('oracle-bbs.css').read_bytes()
if any(p.is_symlink() or not p.is_file() for p in (css,index)):
    raise ValueError("Check Open WebUI files")
original, page = css.read_bytes(), index.read_bytes()
old, new = b'/static/custom.css?v=oracle4', b'/static/custom.css?v=oracle-bbs01'
if page.count(old) != 1 or b'ORACLE BBS 01' in original:
    raise ValueError("Expected unmodified comfort v4 installation")
backup = Path(__file__).parent / ('comfort-backup-' + str(time.time_ns()))
backup.mkdir(mode=0o700)
for p in (css,index):
    shutil.copy2(p, backup / p.name)


def replace(p, before, after):
    temp = p.with_name(p.name + '.bbs-tmp')
    with temp.open('xb') as f:
        f.write(after)
    temp.chmod(p.stat().st_mode & 0o777)
    if p.read_bytes() != before:
        raise ValueError("Concurrent edit")
    os.replace(temp,p)


updated = original + b'\n' + theme
replace(css,original,updated)
try:
    replace(index,page,page.replace(old,new))
except Exception:
    replace(css,updated,original)
    raise
print(backup, len(updated))
