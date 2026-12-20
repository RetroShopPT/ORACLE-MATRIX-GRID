from pathlib import Path
import tempfile,json
import adaptive43 as a

with tempfile.TemporaryDirectory() as t:
    out=Path(t)
    tasks=['clock','endian','rotate']
    rows=[dict(status='quarantine',task='rotate',attempts=[['qwen','x=1, y=0, n=3: expected 999, got 0']]),
          dict(status='verified',task='clock',first_pass=True)]
    (out/'history.jsonl').write_text('invalid\n'+'\n'.join(map(json.dumps,rows)))
    assert a.choose(out,tasks,1)=='rotate'
    assert [a.choose(out,tasks,k) for k in (0,2,4)]==tasks
    assert a.replay(out,'rotate')==[(1,0,3,8)]
    assert not a.replay(out,'clock')
    p=out/'m.json'
    p.write_text('{"parts":[1]}')
    a.backup(p)
    p.write_text('{')
    assert a.recall(p,lambda r:r['parts'])=={'parts':[1]}
    row=[0]*33
    row[19:23]=[1,2,3,4]
    row[4]=0x02040103
    assert a.irq_order([row])==[2,0,3,1]
    try:
        a.irq_order([[0]*33])
    except ValueError:
        pass
    else:
        raise AssertionError('ambiguous order accepted')
    print('PASS scheduling, replay, recovery and permutation tests')
