"""Layer the optional Copper header over a BBS 02 installation."""
from pathlib import Path
import shutil
import sys
import time

root = Path(sys.argv[1]).resolve(strict=True)
base = Path(__file__).resolve().parent
index = root / 'frontend/index.html'
target = root / 'static/oracle-copper01.css'
anchor = b'<link rel="stylesheet" href="/static/oracle-bbs02.css">'
link = b'<link rel="stylesheet" href="/static/oracle-copper01.css">'
data = (base / 'copper.css').read_bytes()
raw = index.read_bytes()
if index.is_symlink() or target.parent.is_symlink() or raw.count(anchor) != 1:
    raise ValueError("Unexpected installation")
if link in raw and target.read_bytes() == data:
    print("Already installed")
    sys.exit(0)
if link in raw or target.exists() or not data.startswith(b'/* ORACLE'):
    raise ValueError("Check existing files")
backup = base / ('pre-copper-' + str(time.time_ns()))
backup.mkdir(mode=0o700)
shutil.copy2(index, backup/'index.html')
temp = index.with_name('index.html.copper-tmp')
created = []
try:
    for dest, content in [(target, data), (temp,raw.replace(anchor,anchor+b'\n'+link))]:
        with dest.open('xb') as f:
            created.append(dest)
            f.write(content)
        dest.chmod(index.stat().st_mode & 0o777)
        if dest.read_bytes() != content:
            raise OSError("Incomplete write")
    if index.read_bytes() != raw:
        raise ValueError("Concurrent edit")
    temp.replace(index)
except Exception:
    for p in created:
        p.unlink(missing_ok=True)
    raise
print('Copper installed',backup)
