from pathlib import Path
from olie52 import lookup52
p=Path('bridge.py')
s=p.read_bytes()
needle=b'    computed=lookup(question) or exact(question)'
if s.count(needle)!=1 or not lookup52('Escreve uma funcao em C para calcular o carry de uma soma de dois uint32_t.'):
    raise RuntimeError('missing validation or unexpected bridge')
if lookup52('Escreve uma funcao em C para calcular o carry de uma soma de dois uint32_t e explica'):
    raise RuntimeError('overmatch')
new=s.replace(needle,b'    from .olie52 import lookup52\n    computed=lookup52(question) or lookup(question) or exact(question)')
compile(new,str(p),'exec')
with open('bridge.pre52','xb') as f:
    f.write(s)
Path('bridge.stage52').write_bytes(new)
Path('bridge.stage52').replace(p)
