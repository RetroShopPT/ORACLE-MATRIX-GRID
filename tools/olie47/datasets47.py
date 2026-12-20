"""One-time staging. Never execute dataset code."""
from pathlib import Path
import gzip,sys,json,hashlib,urllib.request,concurrent.futures
L=Path(__file__).resolve().parent/'lab47'
sys.path.insert(0,str(L/'vendor'))
D=L/'data'
D.mkdir(exist_ok=True)
URLS={name+'.json.gz':'https://raw.githubusercontent.com/SingleStepTests/680x0/e0d5ece9670205cc84a0101081837deb446f86a3/68000/v1/'+name+'.json.gz' for name in ('ADD.l','SUB.l','AND.l','OR.l','EOR.l','SWAP','NOT.l','EXT.l','ASL.b')}
URLS.update({lang+'.parquet':'https://huggingface.co/datasets/bigcode/humanevalpack/resolve/9a41762f73a8cb23bb5811b73d5aab164efcf378/'+lang+'/test-00000-of-00001.parquet' for lang in ('cpp','python','rust','go','java','js')})
URLS['ocr.parquet']='https://huggingface.co/datasets/nvidia/OpenCodeReasoning/resolve/20a1ca19c0d050fe9057fc08339d6b370ec1c67a/split_0/train-00000-of-00030.parquet'
def get(name):
    p=D/name
    try:
        if not p.exists():
            with urllib.request.urlopen(URLS[name],timeout=200) as r:
                raw=r.read(260000001)
            if len(raw)>260000000:raise ValueError('size')
        else:raw=p.read_bytes()
        if name=='ocr.parquet' and hashlib.sha256(raw).hexdigest()!='e4f4ee6da02d2b590e4746056e23c3ebabba638f1033a7263530a399938513f2':
            raise ValueError('OCR integrity')
        if name.endswith('.gz'):
            rows=json.loads(gzip.decompress(raw))
            assert 'initial' in rows[0] and 'final' in rows[0]
            count=len(rows)
        elif name.endswith('.parquet'):
            import pyarrow.parquet as pq,io
            count=pq.ParquetFile(io.BytesIO(raw)).metadata.num_rows
        else:
            count=len(json.loads(raw)['rows'])
        if not p.exists():p.write_bytes(raw)
        return dict(rows=count,sha=hashlib.sha256(raw).hexdigest(),source=URLS[name],role='staging' if name=='ocr.parquet' else 'eval')
    except Exception as e:return dict(error=str(e)[:160])
if __name__=='__main__':
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        report=dict(zip(URLS,pool.map(get,URLS)))
    (D/'manifest.json').write_text(json.dumps(report))
    print({k:v.get('rows',v.get('error')) for k,v in report.items()})
