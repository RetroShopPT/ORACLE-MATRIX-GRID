from rtl47 import B,S,os,tempfile
import sys
V=B/'lab47/vendor'
sys.path.insert(0,str(V))
os.environ['PYTHONPATH']=os.pathsep.join(map(str,[B,V]))
import cocotb
from cocotb.triggers import Timer
@cocotb.test()
async def shifts(dut):
    for desc in range(2):
        for k in range(16):
            for x,y in [(0,65535),(65535,0),(0x4321,0x7654),(1,32768)]:
                dut.desc.value=desc
                dut.shift.value=k
                dut.new_val.value=x
                dut.old_val.value=y
                await Timer(1,unit='ns')
                expected=((x<<k)|(y>>(16-k))) if desc else ((x>>k)|(y<<(16-k)))
                assert int(dut.out.value)==expected&65535
if __name__=='__main__':
    from cocotb_tools.runner import get_runner,get_results
    r=get_runner('icarus')
    with tempfile.TemporaryDirectory(dir=B/'lab47') as d:
        top='agnus_blitter_barrelshifter'
        r.build(sources=[B/'lab46'/(top+'.v')],hdl_toplevel=top,build_dir=d,timescale=('1ns','1ps'))
        path=r.test(hdl_toplevel=top,test_module='coco47',build_dir=d)
        if get_results(path)!=(1,0):raise ValueError('shift')
        print('128 shifts passed')
