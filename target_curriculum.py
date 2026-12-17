"""Language-specific, pure one-operation code generation. No arbitrary source execution."""
import re,hashlib,json,ast
from generated_code import parse,emit,OPS
LANGS=("ARM64","NEON","Metal","VHDL")
BIN={"and":"and","or":"orr","xor":"eor"}
def clean(s):
    s=s.strip()
    if s.startswith("```") and s.endswith("```"):s=s.split("\n",1)[-1][:-3].strip()
    if len(s)>100 or "\n" in s or "\r" in s:raise ValueError("one expression only")
    return s
def normalize(lang,value):
    s=clean(value)
    if lang=="ARM64":
        m=re.fullmatch(r"(and|orr|eor)\s+w0\s*,\s*(w[01])\s*,\s*(w[01])",s,re.I)
        if m:return f"{m[1].lower()} w0, {m[2].lower()}, {m[3].lower()}"
        m=re.fullmatch(r"(lsl|lsr)\s+w0\s*,\s*(w[01])\s*,\s*#([0-7])",s,re.I)
        if m:return f"{m[1].lower()} w0, {m[2].lower()}, #{m[3]}"
    elif lang=="NEON":
        m=re.fullmatch(r"(vandq_u8|vorrq_u8|veorq_u8)\s*\(\s*([xy])\s*,\s*([xy])\s*\)",s)
        if m:return f"{m[1]}({m[2]}, {m[3]})"
        m=re.fullmatch(r"(vshlq_n_u8|vshrq_n_u8)\s*\(\s*([xy])\s*,\s*([1-7])\s*\)",s)
        if m:return f"{m[1]}({m[2]}, {m[3]})"
    elif lang=="Metal":
        node=parse(re.sub(r"(?<=\d)[uU]\b","",s))
        def typed(n):
            if isinstance(n,ast.Name):return n.id
            if isinstance(n,ast.Constant):return str(n.value)+"u"
            return "("+typed(n.left)+" "+OPS[type(n.op)][0]+" "+typed(n.right)+")"
        return typed(node)
    elif lang=="VHDL":
        m=re.fullmatch(r"([xy])\s+(and|or|xor)\s+([xy])",s,re.I)
        if m:return f"{m[1].lower()} {m[2].lower()} {m[3].lower()}"
        m=re.fullmatch(r"(shift_left|shift_right)\s*\(\s*([xy])\s*,\s*([0-7])\s*\)",s,re.I)
        if m:return f"{m[1].lower()}({m[2].lower()}, {m[3]})"
    raise ValueError("outside target grammar")
def expected(spec,x,y):
    op,source,n=spec
    a=x if source=="x" else y
    if op=="and":return x&y
    if op=="or":return x|y
    if op=="xor":return x^y
    if op=="left":return (a<<n)&255
    if op=="right":return a>>n
    raise ValueError("spec")
def answer(lang,spec):
    op,source,n=spec
    if op in BIN:
        if lang=="ARM64":return f"{BIN[op]} w0, w0, w1"
        if lang=="NEON":return f"v{BIN[op]}q_u8(x, y)"
        if lang=="Metal":return "x "+{"and":"&","or":"|","xor":"^"}[op]+" y"
        return f"x {op} y"
    if lang=="ARM64":return f"{'lsl' if op=='left' else 'lsr'} w0, {'w0' if source=='x' else 'w1'}, #{n}"
    if lang=="NEON":return f"vsh{'l' if op=='left' else 'r'}q_n_u8({source}, {n})"
    if lang=="Metal":return f"{source} {'<<' if op=='left' else '>>'} {n}"
    return f"shift_{op}({source}, {n})"
def curriculum(bucket):
    k=1+bucket%7;j=1+(bucket+3)%7
    train=[("and","x",0),("or","x",0),("left","x",k),("right","y",k)]
    hold=[("xor","x",0),("left","y",j),("right","x",j)]
    def row(lang,spec):
        op,src,n=spec
        task=f"compute x bitwise {op.upper()} y" if op in BIN else f"logically shift {src} {op} by {n} bits"
        fmt={"ARM64":"one AArch64 instruction only, x=w0, y=w1, result=w0, and trusted harness appends ret","NEON":"one ARM NEON uint8x16_t intrinsic expression with x,y","Metal":"one Metal uint expression with x,y and decimal constants; no suffix required","VHDL":"one numeric_std unsigned(7 downto 0) expression with x,y"}[lang]
        return {"family":lang,"prompt":f"{lang}: {task}; inputs unsigned bytes, result low 8 bits. Return {fmt}. No explanation or assignment.","answer":answer(lang,spec),"spec":list(spec)}
    return [row(l,s) for l in LANGS for s in train],[row(l,s) for l in LANGS for s in hold]
def fingerprint(train,hold):return hashlib.sha256(json.dumps([train,hold],sort_keys=True).encode()).hexdigest()

def semantic_pass(lang,value,spec):
    """Independent restricted interpretation for teacher review; native validation remains separate."""
    from generated_code import evaluate
    try:s=normalize(lang,value)
    except (ValueError,SyntaxError,RecursionError):return False
    if lang=="Metal":
        node=parse(re.sub(r"(?<=\d)[uU]\b","",s))
        def run(x,y):return evaluate(node,x,y)&255
    else:
        if lang=="ARM64":
            op,_,a,b=s.replace(",","").split();a="x" if a=="w0" else "y"
            if b in ("w0","w1"):b="x" if b=="w0" else "y"
            else:b=int(b[1:])
            op={"and":"and","orr":"or","eor":"xor","lsl":"left","lsr":"right"}[op]
        elif lang=="NEON":
            m=re.fullmatch(r"(\w+)\(([xy]), ([xy1-7])\)",s);op,a,b=m.groups()
            op={"vandq_u8":"and","vorrq_u8":"or","veorq_u8":"xor","vshlq_n_u8":"left","vshrq_n_u8":"right"}[op]
            if b.isdigit():b=int(b)
        else:
            if s.startswith("shift_"):
                m=re.fullmatch(r"shift_(left|right)\(([xy]), ([0-7])\)",s);op,a,b=m.groups();b=int(b)
            else:a,op,b=s.split()
        def run(x,y):
            aa=x if a=="x" else y
            bb=b if isinstance(b,int) else x if b=="x" else y
            return {"and":lambda:aa&bb,"or":lambda:aa|bb,"xor":lambda:aa^bb,"left":lambda:(aa<<bb)&255,"right":lambda:aa>>bb}[op]()
    return all(run(x,y)==expected(spec,x,y) for x in range(256) for y in range(256))
