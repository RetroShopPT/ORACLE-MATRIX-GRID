"""Inject a single V flag defect in a temporary build. Never publish test vectors."""
import tempfile
from pathlib import Path
from unittest.mock import patch
import check46 as c
original=c.emit
def faulty(code):
    text=original(code)
    return text.replace('v*2+c','(v^1)*2+c') if code==0xe100 else text
with tempfile.TemporaryDirectory(dir=c.BASE) as t,patch.object(c,'emit',faulty):
    try:
        c.main(Path(t))
    except ValueError as exc:
        if 'ASL.B #8,D0' not in str(exc):
            raise
        print('PASS rejected V mismatch',exc)
    except c.subprocess.CalledProcessError as exc:
        if c.WIN or exc.returncode!=3 or not str(exc.cmd[0]).endswith('/diff'):
            raise
        print('PASS rejected V mismatch')
    else:
        raise AssertionError('fault accepted')
