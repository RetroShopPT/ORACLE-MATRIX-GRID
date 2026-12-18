"""OLIE v2.1: original deterministic synthetic trace bank, no generated code execution."""
import hashlib,json,random,re,datetime as dt
DOMAINS=("cpp","python","arm64","verilog","fpga")
FAMILIES=("arithmetic","bits","sequence","control")
def example(d,f,a,b):
    if d=="cpp":
        if f=="arithmetic":return f"uint16_t z=uint16_t({a}u*{b}u); print z as unsigned.",(a*b)%65536
        if f=="bits":return f"unsigned z=({a}u ^ {b}u)&255u; print z.",(a^b)&255
        if f=="sequence":return f"int s=0; for(int i=0;i<{b};++i) s+={a}+i; print s.",sum(a+i for i in range(b))
        return f"unsigned z=({a}u>{b}u)?{a}u-{b}u:{b}u-{a}u; print z.",abs(a-b)
    if d=="python":
        if f=="arithmetic":return f"print(({a}*{b}+7)%97)",(a*b+7)%97
        if f=="bits":return f"print(({a} | {b}) & 255)",(a|b)&255
        if f=="sequence":return f"print(sum({a}+i for i in range({b})))",sum(a+i for i in range(b))
        return f"print({a} if {a}%2==0 else {a}+{b})",a if a%2==0 else a+b
    if d=="arm64":
        if f=="arithmetic":return f"w0={a}, w1={b}; ADD w2,w0,w1; read unsigned w2.",a+b
        if f=="bits":return f"w0={a}, w1={b}; EOR w2,w0,w1; read unsigned w2.",a^b
        if f=="sequence":return f"w0={a}; LSL w2,w0,#2; ADD w2,w2,#{b}; read unsigned w2.",a*4+b
        return f"w0={a},w1={b}; CMP w0,w1; CSEL w2,w0,w1,HI; read unsigned w2.",max(a,b)
    if d=="verilog":
        if f=="arithmetic":return f"wire [7:0] z = 9'd{a} + 9'd{b}; read unsigned z.",(a+b)%256
        if f=="bits":return f"wire [7:0] z = 9'd{a} ^ 9'd{b}; read z.",(a^b)%256
        if f=="sequence":return f"reg [8:0] q starts at {a}; always @(posedge clk) q<=q+9'd{b}; after 3 edges read q.",(a+3*b)%512
        return f"wire [8:0] z = (9'd{a} > 9'd{b}) ? 9'd{a} : 9'd{b}; read z.",max(a,b)
    if f=="arithmetic":return f"8-bit wrapping accumulator starts at {a%256} (operand {a}); adds {b} per cycle. Value after 4 cycles?",(a+4*b)%256
    if f=="bits":return f"9-bit combinational XOR logic inputs {a},{b}; decimal output?",a^b
    if f=="sequence":return f"A synchronous pipeline produces one word per cycle after {b} fill cycles. First word on cycle {b+1}; how many words through cycle {a+b+1} inclusive?",a+1
    return f"FIFO depth 512 initially contains {a} words. Exactly {b} accepted writes, no reads; occupancy?",a+b
def bank():
    out=[]
    for di,d in enumerate(DOMAINS):
        for fi,f in enumerate(FAMILIES):
            keys=list(range(300));random.Random(21021+di*17+fi).shuffle(keys)
            for i,a in enumerate(keys):
                b=1+(a*13+fi*7+di)%31
                split="train" if i<240 else "validation" if i<270 else "test"
                q,y=example(d,f,a,b)
                out.append(dict(id=f"{d}:{f}:{a}",domain=d,family=f,split=split,prompt=f"{d.upper()}: {q} Respond with only the decimal integer.",answer=str(y)))
    return out
def digest(data):return hashlib.sha256(json.dumps(data,sort_keys=True,separators=(",",":")).encode()).hexdigest()
def audit(data):
    if len(data)!=6000 or len({r["id"] for r in data})!=6000 or len({r["prompt"] for r in data})!=6000:raise ValueError("duplicate or incomplete bank")
    for d in DOMAINS:
        for f in FAMILIES:
            for s,n in (("train",240),("validation",30),("test",30)):
                if sum(r["domain"]==d and r["family"]==f and r["split"]==s for r in data)!=n:raise ValueError("partition")
    return digest(data)
def batch(data,domain,day):
    if domain not in DOMAINS:raise ValueError("domain")
    seed=dt.date.fromisoformat(day).toordinal()
    out={s:[] for s in ("train","validation","test")}
    for fi,f in enumerate(FAMILIES):
        for s,n in (("train",10),("validation",3),("test",4)):
            pool=[r for r in data if r["domain"]==domain and r["family"]==f and r["split"]==s]
            # Holdouts never train. Test samples rotate within a finite bank; reuse is possible.
            out[s]+=random.Random(seed*37+fi*11+len(s)).sample(pool,n)
    return out
def batch_fingerprint(b):
    return {split: hashlib.sha256(json.dumps(sorted(row["id"] for row in rows), separators=(",",":")).encode()).hexdigest() for split, rows in b.items()}
def parse_answer(text):
    if not isinstance(text,str) or len(text)>120:return None
    s=text.strip()
    m=re.fullmatch(r"(?:Answer\s*:\s*)?([0-9]{1,10})[.]?",s,re.I)
    return int(m[1]) if m else None
def flags(data,outputs):
    if len(data)!=len(outputs):raise ValueError("output count")
    return dict(exact=[isinstance(o,str) and o.strip()==r["answer"] for r,o in zip(data,outputs)],semantic=[parse_answer(o)==int(r["answer"]) for r,o in zip(data,outputs)])
def compare(before,after):
    result={}
    for s in ("validation","test"):
        b,c=before[s],after[s]
        if len(b["semantic"])!=len(c["semantic"]) or not b["semantic"]:raise ValueError("size")
        result[s]=dict(total=len(b["semantic"]),baseline=sum(b["semantic"]),candidate=sum(c["semantic"]),exact_before=sum(b["exact"]),exact_after=sum(c["exact"]),regressions=sum(x and not y for x,y in zip(b["semantic"],c["semantic"])))
    accepted=all(x["candidate"]>x["baseline"] and x["regressions"]==0 and x["exact_after"]>=x["exact_before"] for x in result.values())
    return dict(scores=result,accepted_experimental=accepted,promoted=False)
