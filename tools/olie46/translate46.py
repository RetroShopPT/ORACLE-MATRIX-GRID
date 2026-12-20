"""Specialize each supported 68K register opcode to unsigned C, then AArch64.
ABI x0 = (CCR << 32) | D0 on return. Inputs w0=D0, w1=D1, w2=CCR.
"""
TABLE={}
def add(code,name,bits,arg=0):
    if code in TABLE:
        raise ValueError('duplicate')
    TABLE[code]=(name,bits,arg)

for i,bits in enumerate((8,16,32)):
    for name,base in [('ADD',0xd001),('SUB',0x9001),('CMP',0xb001),('AND',0xc001),('OR',0x8001),('EOR',0xb300),('ADDX',0xd101)]:
        add(base+i*64,name,bits)
    add((0x1001,0x3001,0x2001)[i],'MOVE',bits)
    for name,base in [('NOT',0x4600),('NEG',0x4400),('CLR',0x4200),('TST',0x4a00)]:
        add(base+i*64,name,bits)
    for n in (1,8):
        for j,name in enumerate(('ASR','ASL','LSR','LSL','ROXR','ROXL','ROR','ROL')):
            add(0xe000+((n%8)<<9)+((j%2)<<8)+i*64+(j//2)*8,name,bits,n)
        for j,name in enumerate(('ADDQ','SUBQ')):
            add(0x5000+((n%8)<<9)+(j<<8)+i*64,name,bits,n)
add(0x4840,'SWAP',32)
add(0x4880,'EXT',16)
add(0x48c0,'EXT',32)
add(0x70ff,'MOVEQ',32,-1)
if len(TABLE)!=100:
    raise ValueError('coverage')

def label(code):
    op,w,n=TABLE[code]
    operands=f'#{n},D0' if n else 'D1,D0' if op in 'ADD SUB CMP AND OR EOR ADDX MOVE'.split() else 'D0'
    suffix='' if op in ('MOVEQ','SWAP') else {8:'.B',16:'.W',32:'.L'}[w]
    return op+suffix+' '+operands

def emit(code):
    op,w,n=TABLE[code]
    m=(1<<w)-1
    s=1<<(w-1)
    body=f"""unsigned long long op{code}(unsigned d,unsigned src,unsigned flags){{
 unsigned m={m}u,s={s}u,a=d&m,b=src&m,r=a,x=(flags>>4)&1,c=0,v=0;
"""
    if op in ('ADDQ','SUBQ'):
        body+=f'b={n};'
    if op in ('ADD','ADDX','ADDQ'):
        carry='x' if op=='ADDX' else '0'
        body+=f'unsigned long long t=(unsigned long long)a+b+{carry};r=t&m;x=c=t>>{w};v=(~(a^b)&(a^r)&s)!=0;'
    elif op in ('SUB','CMP','SUBQ','NEG'):
        if op=='NEG':
            body+='b=a;a=0;'
        body+='r=(a-b)&m;c=a<b;v=((a^b)&(a^r)&s)!=0;'
        if op!='CMP':
            body+='x=c;'
    elif op in ('ASR','ASL','LSR','LSL','ROXR','ROXL','ROR','ROL'):
        for _ in range(n):
            if op.endswith('L'):
                bit={'ROL':'c','ROXL':'x'}.get(op,'0')
                body+=f'c=(r&s)!=0;r=((r<<1)|{bit})&m;'
                if op=='ASL':
                    body+='v|=c!=((r&s)!=0);'
            else:
                bit={'ROR':'c*s','ASR':'r&s','ROXR':'x*s'}.get(op,'0')
                body+=f'c=r&1;r=(r>>1)|({bit});'
            if op not in ('ROL','ROR'):
                body+='x=c;'
    else:
        body+='r='+{'MOVE':'b','MOVEQ':'m','TST':'a','CLR':'0','SWAP':'(a<<16)|(a>>16)',
                    'EXT':f'(a&{(1<<(w//2))-1}u)|((a&{1<<(w//2-1)}u)?{m-((1<<(w//2))-1)}u:0)',
                    'EOR':'a^b','AND':'a&b','OR':'a|b','NOT':'a^m'}[op]+';'
    z='(!r && (flags&4))' if op=='ADDX' else '(!r)'
    if op not in ('CMP','TST'):
        body+='d=(d&~m)|r;'
    return body+f'unsigned cc=x*16+((r&s)!=0)*8+{z}*4+v*2+c;return ((unsigned long long)cc<<32)|d;}}\n'
