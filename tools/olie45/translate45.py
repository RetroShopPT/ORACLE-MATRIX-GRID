"""D0,D1 to W0,W1. Shared user-mode integer subset, result only."""
OPS={
  0xd081:('ADD.L D1,D0','add w0,w0,w1'),
  0x9081:('SUB.L D1,D0','sub w0,w0,w1'),
  0xc081:('AND.L D1,D0','and w0,w0,w1'),
  0x8081:('OR.L D1,D0','orr w0,w0,w1'),
  0xb380:('EOR.L D1,D0','eor w0,w0,w1'),
  0x4840:('SWAP D0','ror w0,w0,#16'),
  0x1001:('MOVE.B D1,D0','bfi w0,w1,#0,#8'),
  0x3001:('MOVE.W D1,D0','bfi w0,w1,#0,#16'),
  0x48c0:('EXT.L D0','sxth w0,w0'),
  0x4680:('NOT.L D0','mvn w0,w0')
}
CPUS=(68000,68010,68020,68030,68040,68060)
def translate(cpu,opcode):
    if cpu not in CPUS or opcode not in OPS:
        raise ValueError('unsupported CPU or opcode')
    return OPS[opcode][1]

def result(op,x,y):
    return (x+y,x-y,x&y,x|y,x^y,(x>>16)|(x<<16),
            x//256*256+y%256,x//65536*65536+y%65536,
            int.from_bytes((x%65536).to_bytes(2,'big'),'big',signed=True),~x)[op]&0xffffffff

def pixel(mt,a,b,c):
    return sum(((mt>>(((a>>j&1)<<2)|((b>>j&1)<<1)|(c>>j&1)))&1)<<j for j in range(16))
