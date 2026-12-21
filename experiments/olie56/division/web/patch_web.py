from pathlib import Path
import hashlib, importlib.util

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
GATEWAY=ROOT/'research-v4/oracle_auto_gateway.py'
BACKUP=GATEWAY.with_suffix('.pre-div-web')
MARKER=b'    exact=definition(q)'
INSERT=b'''    # OLIE 5.6: standalone word division on the Windows chat gateway.
    if MODE=="windows" and b["model"]!=EXPERT and n>=128:
        from morpheus_div_web import checked_word_division, approved_messages
        reviewed=checked_word_division(q) if approved_messages(b["messages"]) else None
        if reviewed is not None:return reviewed,"verified-knowledge","stop"
'''
def candidate(old):
    if old.count(MARKER)!=1 or b'morpheus_div_web' in old:
        raise ValueError('unexpected gateway')
    newline=b'\r\n' if b'\r\n' in old else b'\n'
    s=old.replace(MARKER,INSERT.replace(b'\n',newline)+MARKER)
    compile(s,str(GATEWAY),'exec')
    return s
