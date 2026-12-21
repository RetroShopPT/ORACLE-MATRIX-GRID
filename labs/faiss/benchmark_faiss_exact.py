#!/usr/bin/env python3
"""Synthetic, single-thread exact-vector benchmark; no project data or model calls."""
import argparse
import json
import os
import resource
import statistics
import time
from pathlib import Path

# Force common BLAS/OpenMP runtimes to one thread before importing extensions.
for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ[key] = "1"

import numpy as np
import faiss

def normalize(x):
    x /= np.linalg.norm(x, axis=1, keepdims=True)
    return np.ascontiguousarray(x, dtype=np.float32)

def baseline(x, q, k):
    scores = x @ q
    best = np.argpartition(-scores, k-1)[:k]
    best = best[np.argsort(-scores[best])]
    return scores[best], best

def quantiles(samples):
    return {f"p{p}_ms": round(float(np.percentile(samples, p)), 6) for p in (50,95,99)}

def run(n, dim, nq, repeats, k, out):
    rng = np.random.default_rng(20261221+n)
    x = normalize(rng.standard_normal((n,dim), dtype=np.float32))
    qs = normalize(rng.standard_normal((nq,dim), dtype=np.float32))
    k=min(k,n)
    start=time.perf_counter_ns()
    index=faiss.IndexFlatIP(dim)
    index.add(x)
    build_ms=(time.perf_counter_ns()-start)/1e6
    assert index.ntotal==n
    # Warm both paths equally. Timings are per-query after index construction.
    baseline(x,qs[0],k)
    index.search(qs[:1],k)
    ref_ms=[]; faiss_ms=[]; exact=0; shared=0; max_delta=0.0
    for repeat in range(repeats):
        for i,q in enumerate(qs):
            if (i+repeat)%2:
                t=time.perf_counter_ns(); d,j=index.search(q[None,:],k); faiss_ms.append((time.perf_counter_ns()-t)/1e6)
                t=time.perf_counter_ns(); b,ids=baseline(x,q,k); ref_ms.append((time.perf_counter_ns()-t)/1e6)
            else:
                t=time.perf_counter_ns(); b,ids=baseline(x,q,k); ref_ms.append((time.perf_counter_ns()-t)/1e6)
                t=time.perf_counter_ns(); d,j=index.search(q[None,:],k); faiss_ms.append((time.perf_counter_ns()-t)/1e6)
            d,j=d[0],j[0]
            max_delta=max(max_delta,float(np.max(np.abs(d-b))))
            assert np.allclose(d,b,rtol=1e-5,atol=2e-6), (n,i,d,b)
            exact+=int(np.array_equal(j,ids))
            shared+=len(set(j.tolist()) & set(ids.tolist()))
    # Known-neighbour control is separate from the random-query comparison.
    self_ids=np.linspace(0,n-1,num=min(n,8),dtype=np.int64)
    sd,si=index.search(x[self_ids],1)
    assert np.array_equal(si[:,0],self_ids) and np.allclose(sd[:,0],1,atol=2e-6)
    # Persistence only for an index written by this process; never load untrusted files.
    file=out/f"synthetic-{n}.faiss"
    if file.exists(): raise FileExistsError(file)
    faiss.write_index(index,str(file))
    reloaded=faiss.read_index(str(file))
    d1,i1=index.search(qs[:8],k)
    d2,i2=reloaded.search(qs[:8],k)
    assert np.array_equal(i1,i2) and np.array_equal(d1,d2)
    result=dict(n=n,dimension=dim,k=k,unique_queries=nq,repeat_count=repeats,comparisons=nq*repeats,exact_order=exact,recall_at_k=shared/(nq*repeats*k),max_score_delta=max_delta,
                baseline=quantiles(ref_ms),faiss=quantiles(faiss_ms),p50_speedup=statistics.median(ref_ms)/statistics.median(faiss_ms),
                build_ms=round(build_ms,3),persist_bytes=file.stat().st_size,reload_exact=8,self_queries=len(self_ids),peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    assert shared==nq*repeats*k and exact==nq*repeats
    return result

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",required=True,type=Path)
    args=parser.parse_args()
    args.output.mkdir(exist_ok=False)
    faiss.omp_set_num_threads(1)
    result={"method":"same normalized synthetic fp32 vectors, NumPy dot+argpartition vs FAISS IndexFlatIP","faiss":faiss.__version__,"numpy":np.__version__,"threads":faiss.omp_get_max_threads(),"model_inference":False,"training":False,"results":[]}
    for n in (20,1000,10000,50000):
        row=run(n,384,64,3,5,args.output)
        result["results"].append(row)
        print(json.dumps(row),flush=True)
    with (args.output/"report.json").open("x",encoding="utf-8") as file:
        json.dump(result,file,indent=2)
    print("PASS exact retrieval and trusted index roundtrip",flush=True)

if __name__=="__main__":
    main()
