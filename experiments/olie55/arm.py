from prepare import *
sys.path.insert(0,str(root/'olie-technical-v21/lab46/vendor'))
from unicorn import Uc,UC_ARCH_ARM64,UC_MODE_ARM
from unicorn.arm64_const import UC_ARM64_REG_X0,UC_ARM64_REG_LR,UC_ARM64_REG_PC
import struct
ops={0xc0c1:'mulu',0xc1c1:'muls',0x80c1:'divu',0x81c1:'divs',0xc141:'exg',0xc149:'exga',0xc189:'exgda',0xb308:'cmpmb',0xb348:'cmpmw',0xb388:'cmpml'}
def translate(op,name):
    code='unsigned a=p[0],b=p[1],x=p[2],y=p[3],s=p[5],r;'
    if name.startswith('mul'):
        t='short' if name=='muls' else 'unsigned short'
        code+=f'a=r=(unsigned)({t})a*(unsigned)({t})b;s=(s&16)|((r>>31)*8)|(!r*4);'
    elif name.startswith('div'):
        t='int' if name=='divs' else 'unsigned'
        code+=f'{t} u=a,v=({t} short)b;'.replace('int short','short')
        code+='if(!v)return;long long q=(long long)u/v;'
        code+='if(q < -32768 || q>32767)return;' if name=='divs' else 'if(q>65535)return;'
        code+='r=q&65535;a=((unsigned)(u-q*v)<<16)|r;s=(s&16)|((r>>15)*8)|(!r*4);'
    elif name.startswith('cmpm'):
        n={'b':8,'w':16,'l':32}[name[-1]]
        code+=f'unsigned l=b>>{32-n},h=a>>{32-n},m=1u<<{n-1};r=(l-h)&(m+(m-1));x+={n//8};y+={n//8};'
        code+='s=(s&16)|((r&m)?8:0)|(!r*4)|(((l^h)&(l^r)&m)?2:0)|(l<h);'
    else:
        code+=dict(exg='r=a;a=b;b=r;',exga='r=x;x=y;y=r;',exgda='r=a;a=y;y=r;')[name]
    return f'void op{op}(unsigned*p){{'+code+'p[0]=a;p[1]=b;p[2]=x;p[3]=y;p[4]+=2;p[5]=s;}\n'
def arm():
    Path('ops.c').write_text(''.join(translate(k,v) for k,v in ops.items()))
    run(cc,'--target=aarch64-none-elf','-O2','-ffreestanding','-mgeneral-regs-only','-fno-slp-vectorize','-fno-vectorize','-c','ops.c','-o','ops.o')
    if b'R_AARCH64' in sp.check_output([cc.parent/'llvm-readelf.exe','-r','ops.o']):raise ValueError('relocations')
    run(cc.parent/'llvm-objcopy.exe','-O','binary','--only-section=.text','ops.o','ops.bin')
    syms={v[2]:int(v[0],16) for line in sp.check_output([cc.parent/'llvm-nm.exe','ops.o'],text=True).splitlines() if len(v:=line.split())==3 and v[1]=='T'}
    u=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
    u.mem_map(0x10000,0x30000)
    u.mem_write(0x10000,Path('ops.bin').read_bytes())
    def execute(op,a,b,s):
        u.mem_write(0x30000,struct.pack('<6I',a,b,1024,1280,4096,s))
        u.reg_write(UC_ARM64_REG_X0,0x30000)
        u.reg_write(UC_ARM64_REG_LR,0x2fff0)
        u.emu_start(0x10000+syms['op'+str(op)],0x2fff0,count=256)
        if u.reg_read(UC_ARM64_REG_PC)!=0x2fff0:raise ValueError('ARM timeout')
        return struct.unpack('<6I',u.mem_read(0x30000,24))
    return execute
