"""Apply BBS 02 on an existing BBS 01 installation without restarting WebUI."""
import os
from pathlib import Path
import shutil
import sys
import time

root = Path(sys.argv[1]).resolve(strict=True)
base = Path(__file__).resolve().parent
index = root / 'frontend/index.html'
assets = root / 'static'
css = assets / 'oracle-bbs02.css'
js = assets / 'oracle-bbs02.js'
old = b'/static/custom.css?v=oracle-bbs01'
if index.is_symlink() or assets.is_symlink() or not index.is_file():
    raise ValueError('Unexpected WebUI path')
raw = index.read_bytes()
if raw.count(old) != 1 or b'oracle-bbs02' in raw or raw.count(b'</head>') != 1:
    raise ValueError('Expected BBS 01 only')
tags = (b'<link rel="stylesheet" href="/static/oracle-bbs02.css">\n'
        b'<script defer src="/static/oracle-bbs02.js"></script>\n')
updated = raw.replace(b'</head>', tags + b'</head>')
backup = base / ('bbs01-backup-' + str(time.time_ns()))
backup.mkdir(mode=0o700)
shutil.copy2(index,backup/'index.html')
temp = index.with_name('index.html.bbs2.tmp')
created = []
try:
    for dest, data in [(css,(base/'fx.css').read_bytes()),
                       (js,(base/'oracle-fx.js').read_bytes()),(temp,updated)]:
        with dest.open('xb') as f:
            created.append(dest)
            f.write(data)
        dest.chmod(index.stat().st_mode & 0o777)
        if dest.read_bytes() != data:
            raise OSError('Incomplete asset')
    if index.read_bytes() != raw:
        raise ValueError('Concurrent edit')
    os.replace(temp,index)
except Exception:
    for path in created:
        path.unlink(missing_ok=True)
    raise
print('BBS 02 installed, backup',backup)
