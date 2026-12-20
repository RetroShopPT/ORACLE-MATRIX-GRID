import hashlib,shutil,re,json,os
from pathlib import Path
src=Path(__file__).resolve().parents[1]/'models/gpt-oss'
dst=Path(os.environ['LOCALAPPDATA'])/'Oracle/Morpheus51'
manifest=Path('manifests/registry.ollama.ai/library/gemma3/4b')
if __name__=='__main__':
    dst.mkdir(parents=True,exist_ok=True)
    if shutil.disk_usage(dst).free<50*1024**3:raise RuntimeError('disk reserve')
    raw=(src/manifest).read_bytes()
    m=json.loads(raw)
    (dst/'blobs').mkdir(exist_ok=True)
    for layer in [m['config'],*m['layers']]:
        h=layer['digest'].split(':')[1]
        if not re.fullmatch('[a-f0-9]{64}',h):raise ValueError()
        p=Path('blobs')/('sha256-'+h)
        tmp=(dst/p).with_suffix('.part')
        if not (dst/p).exists():shutil.copyfile(src/p,tmp)
        candidate=dst/p if (dst/p).exists() else tmp
        with candidate.open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=h:raise ValueError(h)
        if candidate==tmp:tmp.replace(dst/p)
        print(layer['size'],flush=True)
    (dst/manifest).parent.mkdir(parents=True,exist_ok=True)
    tmp=(dst/manifest).with_suffix('.part')
    tmp.write_bytes(raw)
    tmp.replace(dst/manifest)
    print('verified')
