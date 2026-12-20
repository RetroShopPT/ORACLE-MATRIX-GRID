import contextlib
import hashlib,os,re,subprocess,tempfile
from pathlib import Path
B=Path(__file__).resolve().parent
S=B.parent/'toolchains/fpga-7fb51915/oss-cad-suite'
os.environ['PATH']=str(S/'bin')+';'+str(S/'lib')+';'+os.environ['PATH']
os.environ['VERILATOR_ROOT']=str(S/'share/verilator')
def run(tool,*args):
    return subprocess.check_output([S/'bin'/(tool+'.exe'),*args],timeout=25,text=True)
if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir=B/'lab47') as d, contextlib.chdir(d):
        src=B/'lab47/verilog-eval/dataset_spec-to-rtl'
        for part,h in zip(['ref','test'],['9E4ED373DE888786609CC3DFD4FF1A6A6708392562A5AABF5B8A8ECA07A0C424','EF34C89CB59C0429DB243A844263FCF809F87D869B0CCF7DE5FC8358268C4E82']):
            raw=(src/f'Prob001_zero_{part}.sv').read_bytes().replace(b'\r\n',b'\n')
            if h.lower() not in [hashlib.sha256(b).hexdigest() for b in (raw,raw.replace(b'\n',b'\r\n'))]: raise ValueError(part)
            Path(part+'.sv').write_bytes(re.sub(rb"(?m)^.*\$dump.*$",b"",raw))
        Path('dut.sv').write_text("module TopModule(output zero); assign zero=1'b0; endmodule")
        run('iverilog','-g2012','-s','tb','-o','sim','ref.sv','test.sv','dut.sv')
        out=run('vvp','sim')
        if not re.search(r'Mismatches: 0 in [1-9]\d* samples',out):raise ValueError(out)
        print(out)
        print(run('verilator_bin','--lint-only','-Wno-fatal',B/'lab46/agnus_blitter_barrelshifter.v'))
