from prepare import *
import time,statistics
w.out=base
w.guard()
samples={'original':[],'candidate':[]}
for k in samples:
    run(w.tools/'cmake.exe','--build',base/k/'build','--target','neo68k_bus_cpu_test','-j','2')
for r in range(4):
    for k in list(samples)[::(-1 if r%2 else 1)]:
        w.guard()
        start=time.perf_counter()
        data=sp.check_output([base/k/'build/neo68k_bus_cpu_test.exe'],timeout=150)
        duration=time.perf_counter()-start
        if b'PASS' not in data: raise ValueError('incomplete')
        samples[k].append(duration)
        print(k,duration,flush=True)
        Path('suite-progress.json').write_text(json.dumps(samples))
Path('suite.tmp').write_text(json.dumps(samples))
Path('suite.tmp').replace('suite.json')
