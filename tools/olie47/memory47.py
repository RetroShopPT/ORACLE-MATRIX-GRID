import os,sys,json,subprocess
from pathlib import Path
B=Path(__file__).resolve().parent
L=B/'lab47'
os.environ.update(OMP_NUM_THREADS='1',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1')
if __name__=='__main__':
    if 'encode' in sys.argv:
        sys.path.insert(0,str(B.parent/'oracle-fusion/oracle_routing_v1'))
        import semantic_v4
        (L/'vectors.tmp').write_text(json.dumps(semantic_v4.encode(json.loads(sys.stdin.read()))))
        sys.exit()
    sys.path.insert(0,str(L/'vendor'))
    import tree_sitter as ts,tree_sitter_c,faiss,numpy as np,qdrant_client as qc
    parser=ts.Parser(ts.Language(tree_sitter_c.language()))
    rows=[]
    for task in ('clock','endian','rotate'):
        p=L/(task+'-verified.json')
        if not p.exists():p=B.parent/'olie-specialist-c68k-arm64-v1/functions43'/(task+'.json')
        row=json.loads(p.read_bytes())
        if row['task']!=task or parser.parse(row['code'].encode()).root_node.has_error:raise ValueError(task)
        rows.append(row)
    texts=['passage: '+r['task']+' '+r['code'] for r in rows]+['query: '+r['task']+' function' for r in rows]
    subprocess.run([sys.executable,'-B',__file__,'encode'],input=json.dumps(texts),text=True,check=True,timeout=120)
    x=np.array(json.loads((L/'vectors.tmp').read_bytes()),dtype='float32')
    index=faiss.IndexFlatIP(x.shape[1])
    index.add(x[:3])
    q=qc.QdrantClient(':memory:')
    q.create_collection('olie',vectors_config=qc.models.VectorParams(size=x.shape[1],distance=qc.models.Distance.DOT))
    q.upsert('olie',[qc.models.PointStruct(id=i,vector=v.tolist()) for i,v in enumerate(x[:3])])
    hits={}
    for i,v in enumerate(x[3:]):
        ids=index.search(v[None,:],3)[1][0].tolist()
        if ids!=[p.id for p in q.query_points('olie',query=v.tolist(),limit=3).points]:raise ValueError('rank')
        hits[rows[i]['task']]=[rows[j]['task'] for j in ids]
    q.close()
    faiss.write_index(index,str(L/'memory.tmp'))
    (L/'memory.tmp').replace(L/'memory.faiss')
    (L/'hits.tmp').write_text(json.dumps(hits))
    (L/'hits.tmp').replace(L/'hits.json')
    print(hits)
