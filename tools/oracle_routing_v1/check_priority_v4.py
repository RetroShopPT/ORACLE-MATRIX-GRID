"""Dry run the installed policy with synthetic admissions. Never starts workers."""
import runpy,sys,tempfile
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
folder=Path(__file__).resolve().parents[2]/'olie-technical-v21'
sys.path.insert(0,str(folder))
scope=runpy.run_path(str(folder/'combined_worker_v2.py'))
run=scope['run']
with tempfile.TemporaryDirectory() as d:
    p=Path(d)
    (p/'CONTINUOUS').touch()
    (p/'worker.py').touch()
    import os
    os.utime(p/'worker.py',(100,100))
    calls=[]
    def fake(*args,**kwargs):
        name=Path(args[0][2]).name
        calls.append(name)
        return SimpleNamespace(stdout='{"status":"new_curriculum_required"}' if name=='worker.py' else '{"status":"completed"}',returncode=0)
    with patch.dict(run.__globals__,ROOT=p,STATE=p,DIR=p),patch('interactive_guard.interactive_busy',return_value=None),patch('subprocess.run',side_effect=fake),patch('datetime.datetime') as clock:
        clock.now.return_value.hour=12
        clock.now.return_value.isoformat.return_value='fixture'
        run()
        run()
        assert calls==['specialist_worker_v1.py','worker.py','specialist_worker_v1.py']
        (p/'xld').mkdir()
        (p/'xld'/'oracle_inference_active.json').touch()
        run()
        assert len(calls)==3
        (p/'PAUSE').touch()
        run()
        assert len(calls)==3
print('PASS: rotation, exhausted curriculum backoff, reservation, pause')
