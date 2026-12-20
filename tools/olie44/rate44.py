"""Tune dedicated batches from validation only. Never inspect test scores."""
import json
def rate(state):
    for p in sorted(state.glob('continuous-*/report.json'),reverse=True):
        report=json.loads(p.read_bytes())
        if report.get('evaluation_scope')!='v44_m68k':
            continue
        v=report['scores']['validation']
        previous=report.get('learning_rate',0.0001)
        if previous not in (0.0001,0.00005,0.000025):
            raise ValueError('unexpected rate')
        if v['regressions'] or v['candidate']<v['baseline']:
            return max(0.000025,previous/2)
        return previous
    return 0.0001

if __name__=='__main__':
    from pathlib import Path
    from tempfile import TemporaryDirectory
    import os
    with TemporaryDirectory() as t:
        root=Path(t)
        assert rate(root)==0.0001
        for i,(before,regress,after) in enumerate([(0.0001,1,0.00005),(0.00005,0,0.00005),(0.00005,1,0.000025),(0.000025,1,0.000025)]):
            p=root/f'continuous-{i:06}'
            p.mkdir()
            (p/'report.json').write_text(json.dumps(dict(evaluation_scope='v44_m68k',learning_rate=before,
                scores=dict(validation=dict(baseline=2,candidate=2,regressions=regress)))))
            assert rate(root)==after
    p=Path(__file__).resolve().with_name('specialist_worker_v1.py')
    raw=p.read_bytes()
    s=raw.decode('utf-8-sig')
    if 'import curriculum44' not in s:
        raise ValueError('install 4.4 first')
    for old,new in [('    params=[p for p in m.parameters() if p.requires_grad];opt=torch.optim.AdamW(params,lr=1e-4)',
        '    import rate44\n    learning_rate=rate44.rate(state) if generation>10000 else 1e-4\n    params=[p for p in m.parameters() if p.requires_grad];opt=torch.optim.AdamW(params,lr=learning_rate)'),
        ('report.update(model="Qwen2.5-Coder-1.5B-Instruct"','report.update(learning_rate=learning_rate,model="Qwen2.5-Coder-1.5B-Instruct"')]:
        if s.count(old)!=1:
            raise ValueError('unexpected worker')
        s=s.replace(old,new)
    compile(s,str(p),'exec')
    with p.with_suffix('.before-rate44').open('xb') as f:
        f.write(raw)
    tmp=p.with_suffix('.tmp-rate44')
    tmp.write_bytes(s.encode())
    if p.read_bytes()!=raw:
        raise ValueError('concurrent change')
    tmp.replace(p)
    print('PASS next dedicated rate',rate(p.parent.parent/'olie-specialist-c68k-arm64-v1/runs'))
