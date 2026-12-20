"""Independent evaluation only. Never run downloaded solution code."""
from pathlib import Path
import tempfile,json,hashlib,sys,gzip,subprocess,os,re
import check46
from translate46 import TABLE,emit
L=Path(__file__).resolve().parent/'lab47'
D=L/'data'
def differential(w):
    (w/'ops.c').write_text(''.join(map(emit,TABLE)))
    fn=check46.arm(w)
    stats={}
    for file in sorted(D.glob('*.json.gz')):
        count=fail=0
        for row in json.loads(gzip.decompress(file.read_bytes())):
            a,b=row['initial'],row['final']
            op=a['prefetch'][0]
            if op not in TABLE:
                continue
            got=fn(op,a['d0'],a['d1'],a['sr']&31)
            fail+=int(got!=((b['sr']&31)<<32|b['d0']))
            count+=1
        stats[file.name]=[count,fail]
    return stats

def audit():
    manifest=json.loads((D/'manifest.json').read_text())
    for name,row in manifest.items():
        if 'sha' in row and hashlib.sha256((D/name).read_bytes()).hexdigest()!=row['sha']:
            raise ValueError(name)
    with tempfile.TemporaryDirectory(dir=L) as tmp:
        report={'external':differential(Path(tmp))}
    sys.path.insert(0,str(L/'vendor'))
    import pyarrow.parquet as pq
    report['eval_languages']={}
    for p in D.glob('*.parquet'):
        if p.name=='ocr.parquet':
            continue
        ids=pq.read_table(p,columns=['task_id']).column(0).to_pylist()
        if len(set(ids))!=164:raise ValueError(p.name)
        report['eval_languages'][p.stem]=len(ids)
    root=L/'verilog-eval/dataset_spec-to-rtl'
    report['rtl_triplets']=sum(all(p.with_name(p.name.replace('_prompt.txt',q)).is_file() for q in ['_test.sv','_ref.sv']) for p in root.glob('*_prompt.txt'))
    print(report)
    (L/'evaluation.json').write_text(json.dumps(report))
if __name__=='__main__':audit()
