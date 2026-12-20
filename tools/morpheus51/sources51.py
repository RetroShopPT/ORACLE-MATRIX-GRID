"""One-time evaluation-only import. No external scripts or HDL execution."""
import urllib.request,json,tarfile,hashlib
from pathlib import Path
L=Path(__file__).resolve().parent/'eval51'
L.mkdir(exist_ok=True)
urls={'amalia.json':'https://huggingface.co/datasets/amalia-llm/pt_exams/resolve/e1342b3ecdbc600b9c7ac07d08436cb27aa1ef56/all.json','glue.tar.gz':'https://huggingface.co/datasets/PORTULAN/glue-ptpt/resolve/ea4e7982937844aa4522f6ba73cd946fdb159e37/glue_data_ptpt_v0.0.1.tar.gz','rtl.json':'https://api.github.com/repos/hkust-zhiyao/RTLLM/git/trees/51ed553d0ffd32797a1a0a13e051656bf302c81f?recursive=1','amiga.json':'https://api.github.com/repos/dirkwhoffmann/vAmigaTS/git/trees/119af0adc097a93ce5b6d3bfd30f72efd44f0fa8?recursive=1'}
def fetch(n,url):
    p=L/n
    if not p.exists():
        with urllib.request.urlopen(url,timeout=60) as f:data=f.read(25000001)
        if len(data)>25000000:raise ValueError(n)
        p.write_bytes(data)
    return p
if __name__=='__main__':
    report={}
    for n,url in urls.items():
        try:
            p=fetch(n,url)
            row=report[n]=dict(url=url,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
            if n=='amalia.json':
                data=json.loads(p.read_bytes())
                print(len(data),str(data)[:400])
                row['items']=len(data)
            elif n=='glue.tar.gz':
                with tarfile.open(p) as t:
                    files=[i.name for i in t if i.isfile()]
                    row['files']=len(files)
                    print(files[:12])
            else:
                data=json.loads(p.read_bytes())
                if data['truncated']:raise ValueError(n)
                files=[i['path'] for i in data['tree'] if i['type']=='blob']
                row['files']=len(files)
                row['tests']=sum(s.endswith('testbench.v' if n=='rtl.json' else '.adf') for s in files)
                print(n,files[:5])
            print(row)
        except Exception as e:print(n,str(e)[:100])
    (L/'manifest.json').write_text(json.dumps(report))
