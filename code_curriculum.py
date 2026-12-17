"""Synthetic programming curriculum; generated text is never executed."""
import ast, operator, json, hashlib
OPS={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.BitAnd:operator.and_,ast.BitOr:operator.or_,ast.BitXor:operator.xor,ast.LShift:operator.lshift,ast.RShift:operator.rshift,ast.Mod:operator.mod,ast.FloorDiv:operator.floordiv}
def evaluate(node,variables,depth=0):
    if depth>16:raise ValueError("depth")
    if isinstance(node,ast.Expression):return evaluate(node.body,variables,depth+1)
    if isinstance(node,ast.Name) and node.id in variables:return variables[node.id]
    if isinstance(node,ast.Constant) and type(node.value)==int and abs(node.value)<=2**32:return node.value
    if isinstance(node,ast.UnaryOp) and isinstance(node.op,(ast.USub,ast.Invert)):
        a=evaluate(node.operand,variables,depth+1);return -a if isinstance(node.op,ast.USub) else ~a
    if isinstance(node,ast.BinOp) and type(node.op) in OPS:
        a=evaluate(node.left,variables,depth+1);b=evaluate(node.right,variables,depth+1)
        if isinstance(node.op,(ast.LShift,ast.RShift)) and not 0<=b<=32:raise ValueError("shift")
        v=OPS[type(node.op)](a,b)
        if abs(v)>2**48:raise ValueError("range")
        return v
    raise ValueError("unsupported expression")
def check(expression,reference):
    expression=expression.strip()
    if expression.startswith("```") and expression.endswith("```"):
        expression=expression.split("\n",1)[-1][:-3].strip()
    if len(expression)>160:return False
    try:
        tree=ast.parse(expression,mode="eval");ref=ast.parse(reference,mode="eval")
        return all(evaluate(tree,{"x":x,"y":y})==evaluate(ref,{"x":x,"y":y}) for x,y in [(0,0),(1,3),(7,4),(255,2),(256,8),(65535,15),(32768,7),(12345,1)])
    except (SyntaxError,ValueError,TypeError,ZeroDivisionError,OverflowError,RecursionError):return False
def curriculum():
    # Project-family labels designate synthetic topic inspiration, not actual project source.
    tr=[
      ("NEO68K","Extract the low 8 bits of unsigned integer x.","x & 255"),
      ("NEO68K","Extract bits 8 to 15 of unsigned integer x.","(x >> 8) & 255"),
      ("NEO68K","Toggle bit y in unsigned integer x.","x ^ (1 << y)"),
      ("NEO68K","Clear bit y in unsigned integer x.","x & ~(1 << y)"),
      ("Display","Extract the five red bits from RGB565 packed integer x.","(x >> 11) & 31"),
      ("Display","Extract the six green bits from RGB565 packed integer x.","(x >> 5) & 63"),
      ("Display","Extract the five blue bits from RGB565 packed integer x.","x & 31"),
      ("Audio","Wrap integer x to an unsigned 16-bit sample.","x & 65535"),
      ("Audio","Convert an unsigned 8-bit sample x to a signed centered value.","x - 128"),
      ("FPGA","Get the bit y of integer x as zero or one.","(x >> y) & 1"),
      ("Storage","Get the byte offset for sector number x, sector size 512.","x * 512"),
      ("Storage","Get the remainder of x after dividing by 512.","x % 512"),
    ]
    va=[
      ("NEO68K","Set bit y in unsigned integer x.","x | (1 << y)"),
      ("NEO68K","Swap the two bytes of a 16-bit unsigned integer x.","((x & 255) << 8) | ((x >> 8) & 255)"),
      ("Display","Extract bits 16 to 23 of a packed integer x.","(x >> 16) & 255"),
      ("Display","Convert an 8-bit channel x to its upper 5 bits.","x >> 3"),
      ("Audio","Wrap x to an unsigned 12-bit sample.","x & 4095"),
      ("FPGA","Make a mask with the lowest y bits set.","(1 << y) - 1"),
      ("Storage","Get the block number for byte offset x with 4096-byte blocks.","x // 4096"),
      ("Storage","Get the byte offset inside a 4096-byte block for x.","x % 4096"),
    ]
    def row(t):return {"family":t[0],"prompt":t[1]+" Return only a single Python expression using x and y, without assignments or explanation.","answer":t[2]}
    return [row(t) for t in tr],[row(t) for t in va]
def fingerprint(train,hold):return hashlib.sha256(json.dumps([train,hold],sort_keys=True).encode()).hexdigest()

def challenge():
    rows=[
      ("NEO68K","Extract the upper 16 bits of unsigned integer x.","(x >> 16) & 65535"),
      ("NEO68K","Keep only the lowest y bits of x.","x & ((1 << y) - 1)"),
      ("Display","Extract the upper 4 bits of a byte x.","(x >> 4) & 15"),
      ("Display","Extract the low 2 bits of integer x.","x & 3"),
      ("Audio","Convert an unsigned 16-bit value x to a centered sample.","x - 32768"),
      ("FPGA","Make a mask with bit y set and all other bits clear.","1 << y"),
      ("Storage","Get the byte offset for block x of size 1024.","x * 1024"),
      ("Storage","Get the block index for byte offset x using 256-byte blocks.","x // 256"),
    ]
    return [{"family":a,"prompt":b+" Return only a single Python expression using x and y, without assignments or explanation.","answer":c} for a,b,c in rows]
