"""OLIE v2: deterministic synthetic trace curriculum; no model-generated code execution."""
import hashlib,json,random
DOMAINS=("C++","Python","ARM64","Verilog","FPGA")
def rows(seed=261218):
    rng=random.Random(seed)
    ranges={"train":range(0,100),"validation":range(100,160),"test":range(160,256)}
    out=[]
    for split,pool in ranges.items():
        n=6 if split=="train" else 3
        for d in DOMAINS:
            for i,a in enumerate(rng.sample(list(pool),n)):
                b=rng.randrange(1,32)
                if d=="C++":
                    q=f"Standard C++: unsigned x={a}, y={b}; unsigned z=(x ^ y) & 255u; What is z?"
                    ans=(a^b)&255
                elif d=="Python":
                    q=f"Python 3: x={a}; y={b}; print((x * 3 + y) % 97). What is printed?"
                    ans=(a*3+b)%97
                elif d=="ARM64":
                    q=f"AArch64: w0={a}, w1={b}; execute ADD w2, w0, w1 then LSL w2, w2, #1. What is unsigned w2?"
                    ans=((a+b)<<1)&0xffffffff
                elif d=="Verilog":
                    q=f"Verilog: wire [7:0] a=8'd{a}, b=8'd{b}; wire [7:0] z=a+b; What unsigned decimal value is z?"
                    ans=(a+b)&255
                else:
                    q=f"FPGA synchronous pipeline: register q starts at {a}. On each rising edge q <= q + {b} modulo 256. After 3 rising edges what is q?"
                    ans=(a+3*b)&255
                out.append(dict(domain=d,split=split,a=a,b=b,prompt=q+" Reply only with the decimal integer.",answer=str(ans)))
    return out
def digest(data):
    return hashlib.sha256(json.dumps(data,sort_keys=True,separators=(",",":")).encode()).hexdigest()
def audit(data):
    assert len(data)==60
    assert len({r["prompt"] for r in data})==len(data)
    for d in DOMAINS:
        groups=[{(r["a"],r["b"]) for r in data if r["domain"]==d and r["split"]==s} for s in ("train","validation","test")]
        assert [len(g) for g in groups]==[6,3,3] and not any(groups[i]&groups[j] for i in range(3) for j in range(i))
    return digest(data)
def score(data,outputs):
    if len(data)!=len(outputs):raise ValueError("prediction count")
    return [isinstance(o,str) and o.strip()==r["answer"] for r,o in zip(data,outputs)]
def verdict(data,base,candidate):
    if len(data)!=len(base) or len(data)!=len(candidate):raise ValueError("score count")
    result={}
    for s in ("validation","test"):
        result[s]={}
        for d in DOMAINS:
            ix=[i for i,r in enumerate(data) if r["split"]==s and r["domain"]==d]
            result[s][d]=dict(total=len(ix),baseline=sum(base[i] for i in ix),candidate=sum(candidate[i] for i in ix),regressions=sum(base[i] and not candidate[i] for i in ix))
    accepted=all(sum(x["candidate"]-x["baseline"] for x in result[s].values())>0 and not any(x["regressions"] for x in result[s].values()) for s in result)
    return dict(per_domain=result,accepted_experimental=accepted,promoted=False)
