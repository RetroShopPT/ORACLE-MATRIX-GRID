from pathlib import Path
import os,hashlib,json,urllib.request
from huggingface_hub import hf_hub_download
root=Path(__file__).resolve().parent/'local-state-v4'/'external'
root.mkdir(parents=True,exist_ok=True)
os.environ['HF_HUB_DISABLE_TELEMETRY']='1'
for kind,repo,rev,files in [
 ('model','intfloat/multilingual-e5-small','614241f622f53c4eeff9890bdc4f31cfecc418b3',['config.json','tokenizer_config.json','tokenizer.json','special_tokens_map.json','model.safetensors']),
 ('dataset','bigcode/humanevalpack','9a41762f73a8cb23bb5811b73d5aab164efcf378',['cpp/test-00000-of-00001.parquet'])]:
    info=json.load(urllib.request.urlopen(f'https://huggingface.co/api/{kind}s/{repo}/revision/{rev}?blobs=true',timeout=30))
    if info['sha']!=rev or info['cardData']['license']!='mit':raise ValueError('revision/license')
    for name in files:
        meta=next(f for f in info['siblings'] if f['rfilename']==name)
        if meta['size']>500000000:raise ValueError('size')
        p=Path(hf_hub_download(repo,name,repo_type=kind,revision=rev,local_dir=root/rev,token=False))
        if p.stat().st_size!=meta['size']:raise ValueError('length')
        if 'lfs' in meta:
            with p.open('rb') as f:
                if hashlib.file_digest(f,'sha256').hexdigest()!=meta['lfs']['sha256']:raise ValueError('digest')
        elif hashlib.sha1(f'blob {meta["size"]}\0'.encode()+p.read_bytes()).hexdigest()!=meta['blobId']:raise ValueError('blob')
        print('verified',name,flush=True)
