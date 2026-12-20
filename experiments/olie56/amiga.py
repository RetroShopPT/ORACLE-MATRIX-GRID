import struct,hashlib,subprocess as sp
from pathlib import Path
bins={'test_hello_vc':'2C1C8E5FA8A7F84EE4A64FFACB804F72519179CB0AF8E2871ACE15FBB1E50717',
'util_muldiv_vc':'E06019896D0AFA5867822F2D8981AA29A7660C8FB7CC6E0FBF4550929AA7894A'}
def image(name,opened):
    data=Path(name).read_bytes()
    if hashlib.sha256(data).hexdigest().upper()!=bins[name]:raise ValueError('binary changed')
    mem=bytearray(8192)
    def write(p,x):struct.pack_into('>I',mem,p,x)
    def words(p,*xs):struct.pack_into('>'+'H'*len(xs),mem,p,*xs)
    pos=0
    def read(n=4):
        nonlocal pos
        pos+=n
        return int.from_bytes(data[pos-n:pos],'big')
    if [read() for _ in range(5)]!=[1011,0,6,0,5]:raise ValueError('header')
    sizes=[read()*4 for _ in range(6)]
    bases=[4096,0x1500,0x1600,0x1640,0x1680,0x16c0]
    for i,base in enumerate(bases):
        kind=read()
        size=read()*4
        if size>sizes[i] or kind not in (1001,1002,1003):raise ValueError('hunk')
        if kind!=1003:
            mem[base:base+size]=data[pos:pos+size]
            pos+=size
        end=read()
        if end==1015:
            while (count:=read(2)):
                target=bases[read(2)]
                for _ in range(count):
                    p=base+read(2)
                    write(p,struct.unpack_from('>I',mem,p)[0]+target)
            pos=(pos+3)&~3
            end=read()
        if end!=1010:raise ValueError(end)
    write(0x150c,0x800)
    write(0x1510,0x1000)
    write(0x1e00,0x1a00)
    words(0x800-0x228,0x203c,0,0xc00 if opened else 0,0x4e75)
    for p in (0x800-0x19e,0xc00-0x1e,0x1000-0x3ba):words(p,0x4e75)
    words(0xc00-0x9c,0x80c1,0x4e75)
    return bytes(mem)
if __name__=='__main__':
    for name in bins:
        for ok in (True,False):
            res=[]
            for build in ('original','candidate'):
                row=list(map(int,sp.check_output([str(Path(build+'-hunk.exe').resolve())],input=image(name,ok),timeout=10).split()))
                print(name,ok,build,row,flush=True)
                res.append(row)
            want=([0,7,0] if name=='test_hello_vc' else [0,27,5]) if ok else [int(name=='test_hello_vc'),1,0]
            if res[0]!=res[1] or res[0][:3]!=want:raise ValueError(want)
