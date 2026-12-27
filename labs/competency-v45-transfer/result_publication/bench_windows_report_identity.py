"""Compare pinned parent vs candidate on identical original synthetic files.
Run on actual Windows Python 3.12+ with the parent supplied as a local file.
No actual reports or source paths involved.
"""
from pathlib import Path
import tempfile, os, time, collections, json, statistics, argparse, importlib.util
import hourly_membership as candidate
def run(parent_path, rounds=7, count=128):
    spec=importlib.util.spec_from_file_location('identity_baseline',parent_path)
    parent=importlib.util.module_from_spec(spec);spec.loader.exec_module(parent)
    results={name:dict(passed=0,rejected=0,ms=[],reasons=collections.Counter()) for name in ('baseline','candidate')}
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as d:
        for i in range(rounds):
            folder=Path(d)/str(i);folder.mkdir(); paths=[]
            for j in range(count):
                p=folder/str(j);p.write_bytes(b'abc')
                os.utime(p,ns=(1234567890000000000,1234567890000000000));paths.append(p)
                for name,mod in ((('baseline',parent),('candidate',candidate)) if (j+i)%2==0 else (('candidate',candidate),('baseline',parent))):
                    item=results[name];t=time.perf_counter_ns()
                    try:
                        assert mod._read_report(p,p.lstat(),3)==b'abc'
                        item['passed']+=1
                    except mod.ScanError as e:item['rejected']+=1;item['reasons'][str(e)]+=1
                    finally:item['ms'].append((time.perf_counter_ns()-t)/1e6)
        for v in results.values():
            values=sorted(v.pop('ms'));v.update(p50_ms=statistics.median(values),p95_ms=values[(len(values)*95+99)//100-1])
    return dict(rounds=rounds,cases_per_round=count,system=os.name,results=results)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('parent');p.add_argument('--rounds',type=int,default=7);p.add_argument('--count',type=int,default=128)
    a=p.parse_args();print(json.dumps(run(a.parent,a.rounds,a.count),sort_keys=True))
