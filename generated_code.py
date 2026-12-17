"""Constrained code synthesis: parse and re-emit only pure unsigned bitwise expressions."""
import ast,operator,re,json,hashlib
OPS={ast.BitAnd:("&",operator.and_),ast.BitOr:("|",operator.or_),ast.BitXor:("^",operator.xor),ast.LShift:("<<",operator.lshift),ast.RShift:(">>",operator.rshift)}
LANGS=("C++","Swift","Verilog")
def parse(value):
    text=value.strip()
    if text.startswith("```") and text.endswith("```"):
        text=text.split("\n",1)[-1][:-3].strip()
    if len(text)>120 or not re.fullmatch(r"[xy0-9() &|^<>\t]+",text):raise ValueError("outside grammar")
    node=ast.parse(text,mode="eval").body
    def validate(n,depth=0):
        if depth>8:raise ValueError("depth")
        if isinstance(n,ast.Name) and n.id in ("x","y"):return
        if isinstance(n,ast.Constant) and type(n.value)==int and 0<=n.value<=65535:return
        if isinstance(n,ast.BinOp) and type(n.op) in OPS:
            if isinstance(n.op,(ast.LShift,ast.RShift)) and not (isinstance(n.right,ast.Constant) and type(n.right.value)==int and 0<=n.right.value<=7):raise ValueError("shift")
            validate(n.left,depth+1);validate(n.right,depth+1);return
        raise ValueError("unsupported")
    validate(node);return node
def emit(n):
    if isinstance(n,ast.Name):return n.id
    if isinstance(n,ast.Constant):return str(n.value)
    return "("+emit(n.left)+" "+OPS[type(n.op)][0]+" "+emit(n.right)+")"
def evaluate(n,x,y):
    if isinstance(n,ast.Name):return x if n.id=="x" else y
    if isinstance(n,ast.Constant):return n.value
    return OPS[type(n.op)][1](evaluate(n.left,x,y),evaluate(n.right,x,y)) & 0xffffffff
def verified(value,reference):
    try:
        n=parse(value);r=parse(reference)
        # Native harness also checks every pair; this prefilter rejects invalid syntax without executing output.
        if all(evaluate(n,x,y)==evaluate(r,x,y) for x in range(256) for y in range(256)):return emit(n)
    except (ValueError,SyntaxError,RecursionError):pass
    return None
def curriculum(bucket):
    # Rotate constants across days; fixed independent operation families per split.
    k=1+bucket%6; m=(1<<k)-1; h=1<<(k+1)
    tr=[("keep low bits of x using mask "+str(m),f"x & {m}"),("bitwise XOR of x and y","x ^ y"),("merge x and y using bitwise OR","x | y"),("shift x right by "+str(k),f"x >> {k}"),("toggle bit "+str(k)+" of x",f"x ^ {1<<k}"),("shift y left by "+str(k),f"y << {k}")]
    ho=[("pack low "+str(k)+" bits of x above low "+str(k)+" bits of y",f"((x & {m}) << {k}) | (y & {m})"),("extract bit "+str(k+1)+" of x as zero or one",f"(x >> {k+1}) & 1"),("set bit "+str(k+1)+" of y",f"y | {h}"),("keep the bits common to x and y","x & y")]
    if bucket>20804:
        daily=1+(bucket*37)%255
        tr[0]=("keep only the bits of x selected by mask "+str(daily),f"x & {daily}")
        ho[2]=("set the bits in y selected by mask "+str(daily),f"y | {daily}")
    def row(lang,t):
        return {"family":lang,"prompt":f"{lang}: Given unsigned 32-bit x and y, each 0..255, {t[0]}. Return only a single expression using x, y, decimal constants, &, |, ^, <<, >> and parentheses. No assignment or explanation.","answer":t[1]}
    train=[row(l,t) for l in LANGS for t in tr];hold=[row(l,t) for l in LANGS for t in ho]
    assert not {x["prompt"] for x in train}&{x["prompt"] for x in hold}
    return train,hold
def fingerprint(train,hold):return hashlib.sha256(json.dumps([train,hold],sort_keys=True).encode()).hexdigest()
