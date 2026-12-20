import functions43 as f
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

def test():
    for expr in ('x//0','f(x)','x.attr','x//(x-x)','0.5','x[0]','x**2','result','n;return 0'):
        try:
            f.function('clock',[expr,'0','a'])
        except (ValueError,SyntaxError):
            continue
        raise AssertionError(expr)
    with TemporaryDirectory() as t:
        w=Path(t)
        f.snapshot(w)
        with patch.object(f,'OUT',w),patch.object(f,'training_blocked',return_value=False):
            for task,(_,ref) in f.TASKS.items():
                with patch.object(f,'propose',side_effect=[['0','0','0'],ref]) as model:
                    result=f.learn(w,task,4321,True)
                    assert result['source']=='qwen-repair' and 'expected' in model.call_args.args[1]
                    print('simulated repair',task,result)
                assert f.learn(w,task,5168,False)['source']=='memory'
    print('PASS')

if __name__=='__main__':
    test()
