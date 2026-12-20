from pathlib import Path
from unittest.mock import patch
import tempfile
import irq43

with tempfile.TemporaryDirectory() as t, patch.object(irq43,'OUT',Path(t)):
    original=irq43.records
    def divergent(name,w):
        data=original(name,w)
        if name=='musashi':
            data[0,1]=(0,)*33
        return data
    with patch.object(irq43,'records',divergent):
        try:
            irq43.main(Path(t))
        except ValueError as exc:
            assert 'architectural mismatch' in str(exc)
        else:
            raise AssertionError('divergence accepted')
    assert not (Path(t)/'irq-memory.json').exists()
    assert irq43.main(Path(t))['initial_errors']==144
    assert irq43.main(Path(t))['initial_errors']==0
    print('PASS divergence, repair and cold restart')
