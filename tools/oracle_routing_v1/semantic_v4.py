"""Offline semantic lookup. Benchmark content never enters the training queue."""
import os, sys, json, sqlite3, re
from pathlib import Path
from contextlib import closing
from functools import lru_cache

BASE=Path(__file__).resolve().parent
STATE=BASE/'local-state-v4'
MODEL=STATE/'external'/'614241f622f53c4eeff9890bdc4f31cfecc418b3'
DATA=STATE/'external'/'9a41762f73a8cb23bb5811b73d5aab164efcf378'/'cpp'/'test-00000-of-00001.parquet'
INDEX=STATE/'cpp-v4.json'

@lru_cache(maxsize=1)
def engine():
    os.environ.update(HF_HUB_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',TOKENIZERS_PARALLELISM='false')
    import torch
    torch.set_num_threads(2)
    from transformers import AutoTokenizer,AutoModel
    return (torch,AutoTokenizer.from_pretrained(str(MODEL),local_files_only=True,trust_remote_code=False),
            AutoModel.from_pretrained(str(MODEL),local_files_only=True,trust_remote_code=False,use_safetensors=True).cpu().eval())

def encode(texts):
    torch,tok,model=engine()
    with torch.inference_mode():
        b=tok(texts,max_length=256,truncation=True,padding=True,return_tensors='pt')
        h=model(**b).last_hidden_state
        mask=b['attention_mask'].unsqueeze(-1)
        return torch.nn.functional.normalize((h*mask).sum(1)/mask.sum(1),dim=1).tolist()

def build():
    sys.path.insert(0,str(STATE/'reader'))
    import duckdb
    rows=duckdb.read_parquet(str(DATA)).project('task_id,entry_point,instruction,docstring').fetchall()
    assert len(rows)==len(set(r[0] for r in rows))==164
    docs=[(i,f,(s or d).strip()[:1200]) for i,f,s,d in rows]
    out=[]
    for i in range(0,len(docs),8):
        batch=docs[i:i+8]
        out.extend(zip(batch,encode(['passage: '+f+' '+s for _,f,s in batch])))
    tmp=INDEX.with_suffix('.tmp')
    tmp.write_text(json.dumps(out),encoding='utf8')
    tmp.replace(INDEX)

# General PT/EN vocabulary shared across C++ identifiers and questions.
ALIASES = {}
for group in (
    'prime primo primos primes', 'number numero numeros numbers', 'integer inteiro inteiros integers',
    'sort ordenar ordena ordenacao classificar', 'sorted ordenado ordenada',
    'vowel vowels vogais vogal', 'remove remover eliminar retirar tira',
    'duplicate duplicates repetidos duplicados', 'palindrome palindromo palindromos',
    'count contar conta quantos quantas', 'character characters caracteres carateres',
    'distinct distintos diferentes', 'letter letras letra letters', 'prefix prefixo prefixos prefixes',
    'substring subcadeia', 'filter filtrar', 'greatest maior largest', 'common comum comuns',
    'divisor divisores', 'factor fatores fator factors', 'median mediana',
    'sum soma somar', 'square squares quadrados quadrado', 'product produto',
    'binary binario binaria', 'triangle triangulo', 'area superficie',
    'word words palavras palavra', 'split dividir separar', 'date data datas', 'valid valida valido validar',
    'even pares par', 'odd impar impares', 'length comprimento tamanho',
    'positive positivo positivos', 'base bases', 'change mudar trocar', 'zero zeros',
    'maximum max maximo maxima', 'element elementos elemento elements',
    'closest proximo proximos', 'right reto retangulo', 'reverse inverter', 'string texto cadeia',
):
    ALIASES.update(dict.fromkeys(group.split(),group.split()[0]))


def terms(text):
    import unicodedata
    text=re.sub(r'([a-z])([A-Z])',r'\1 \2',text)
    text=unicodedata.normalize('NFKD',text.casefold()).encode('ascii','ignore').decode()
    return {ALIASES.get(t,t) for t in re.findall('[a-z0-9]+',text)
            if len(t)>1 and t not in {'is','to','of','by','the','and','in','as','os','de','uma','um','em','da','do','se'}}


def ranked(docs,query,vector,cpp):
    wanted=terms(query)
    def score(row):
        (_,name,description),embedding=row
        sim=sum(a*b for a,b in zip(vector,embedding))
        if not cpp or not wanted:
            return sim
        names=terms(name)
        overlap=len(names & wanted)
        return sim + .14*overlap/max(1,len(names)) + .05*overlap/len(wanted) + .04*len(terms(description)&wanted)/len(wanted)
    return sorted(docs,key=score,reverse=True)


def lookup(docs,query,cpp):
    if cpp and re.fullmatch(r'[A-Za-z_]\w*',query):
        exact=[d for d in docs if d[0][1].casefold()==query.casefold()]
        if exact:
            return exact
    return ranked(docs,query,encode(['query: '+query])[0],cpp)


def search(q):
    if not q.strip() or len(q)>350:raise ValueError('query length')
    if q.startswith('/cpp '):
        docs=json.loads(INDEX.read_bytes())
        query=q[5:]
        label='HumanEvalPack C++'
    else:
        m=re.fullmatch(r'/semantic ([\w.-]+/[\w.-]+)@([a-f0-9]{40}) (.+)',q)
        if not m:raise ValueError('expected /semantic owner/repo@SHA query')
        repo,sha,query=m.groups()
        label=repo+' @ '+sha
        path=BASE/'reviewed-v1.sqlite3'
        with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as db:
            db.execute('pragma trusted_schema=OFF')
            rows=db.execute('SELECT source_path,topic,fact FROM facts WHERE repo=? AND source_commit=? AND reviewed=1 LIMIT 50',(repo,sha)).fetchall()
        docs=[]
        for i in range(0,len(rows),8):
            batch=rows[i:i+8]
            docs.extend(zip(batch,encode(['passage: '+t+' '+f for _,t,f in batch])))
    if not query.strip():raise ValueError('empty query')
    if not docs:return 'Sem referências nesta revisão.'
    hits=lookup(docs,query.strip(),q.startswith('/cpp '))[:3]
    return label+' — resultados por semelhança\n'+'\n'.join(f'[{i}] {f} — {s}' for (i,f,s),_ in hits)

if __name__=='__main__':
    if sys.argv[1]=='build':build()
    for q in sys.argv[2:]:print(ascii(search(q)[:180]),flush=True)
