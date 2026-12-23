"""Compare verified source trees on synthetic parser data only."""
import argparse
import importlib.util
import hashlib
import json
from pathlib import Path
import random
import statistics
import time

import model_probe as candidate

STOP=b'{"done":true,"done_reason":"stop","eval_count":96,"eval_duration":96000000}'


def blob(path):
    data=Path(path).read_bytes()
    return hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()


def load_baseline(path):
    if blob(path)!="85d24e63dbe22901ceb0fed95c940f860510eb21":
        raise ValueError("baseline must match PR34 parser blob")
    spec=importlib.util.spec_from_file_location("baseline_probe",path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def observe(module,frames):
    try:
        return ("ok", module.parse_stream(frames,"ollama",lambda:1))
    except (ValueError,RuntimeError,TypeError,AttributeError) as exc:
        # Differential compares classes not private exception contents.
        return ("error",type(exc).__name__)


def compare(baseline, count=6000):
    rnd=random.Random(2222)
    discrepancies=0
    accepted=0
    encodings=("utf-8","utf-8-sig","utf-16","utf-16-le","utf-16-be",
               "utf-32","utf-32-le","utf-32-be")
    for i in range(count):
        obj={"message":{"content":str(rnd.randrange(-2**32,2**32))+"á😀",
                        "thinking":"synthetic"},"done":False,
             "extension":{"number":rnd.randrange(100)}}
        s=json.dumps(obj,ensure_ascii=False)
        mode=i%12
        if mode<8:
            raw=s.encode(encodings[mode])
        elif mode==8:
            raw=bytearray(s.encode())
        elif mode==9:
            raw=s.replace('"done": false','"done": false, "done": true').encode()
        elif mode==10:
            b=bytearray(s.encode());b[rnd.randrange(len(b))]=255;raw=bytes(b)
        else:
            raw=s[:rnd.randrange(len(s))].encode()
        frames=[raw,STOP]
        before=observe(baseline,frames)
        accepted+=before[0]=="ok"
        if before!=observe(candidate,frames):
            discrepancies+=1
    return dict(cases=count,discrepancies=discrepancies,accepted=accepted,rejected=count-accepted)


def bench(baseline, pairs=12, n=300):
    streams={
        "short":[b'{"message":{"content":"1"},"done":false}',STOP],
        "long":[b'{"message":{"content":"","thinking":"synthetic"},"done":false}']
               +[b'{"message":{"content":"1"},"done":false}']*96+[STOP],
    }
    modules={"baseline":baseline,"candidate":candidate}
    report={}
    for name,frames in streams.items():
        samples={k:[] for k in modules}
        expected=observe(baseline,frames)
        for mod in modules.values():
            for _ in range(30):assert observe(mod,frames)==expected
        for i in range(pairs):
            order=list(modules)
            if i%2:order.reverse()
            for k in order:
                mod=modules[k];local=[]
                for _ in range(n):
                    start=time.perf_counter_ns()
                    value=mod.parse_stream(frames,"ollama",lambda:1)
                    local.append((time.perf_counter_ns()-start)/1000)
                    assert ("ok",value)==expected
                samples[k].append(dict(p50=statistics.median(local),
                                       p95=sorted(local)[int(.95*n)-1]))
        report[name]=dict(frames=len(frames),pairs=pairs,samples_per_pair=n,
                          medians={k:{q:round(statistics.median(x[q] for x in v),3)
                                      for q in ("p50","p95")} for k,v in samples.items()},
                          paired_p50_wins=sum(b["p50"]>c["p50"] for b,c in
                                              zip(samples["baseline"],samples["candidate"])))
    return report


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline",required=True,type=Path)
    args=parser.parse_args()
    base=load_baseline(args.baseline)
    result=compare(base)
    assert result["discrepancies"]==0,result
    print(json.dumps({"baseline_blob":blob(args.baseline),"candidate_blob":blob(candidate.__file__),
                      "differential":result,"timing_us":bench(base)},sort_keys=True))
