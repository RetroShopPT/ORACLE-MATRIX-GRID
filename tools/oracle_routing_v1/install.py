"""Install only against the known v1 MCP call site, retaining an exclusive backup."""
import os
import re
from pathlib import Path

root = Path(__file__).resolve().parent.parent
target = root / "oracle_mcp_v1.py"
backup = root / "oracle_mcp_v1.py.pre-routing-v1"
temp = root / "oracle_mcp_v1.py.routing-v1.tmp"


def install():
    if target.is_symlink() or not target.is_file():
        raise ValueError("Unexpected bridge")
    raw = target.read_bytes()
    text = raw.decode("utf-8")
    if "from oracle_routing_v1.bridge import ask" in text:
        print("Already installed")
        return
    old = ("        result=http(FUSION+'/v1/chat/completions',{'model':'ORACLE FUSION AUTO',"
           "'messages':[{'role':'user','content':args['prompt']}],'stream':False,'max_tokens':256},timeout=")
    tail = "        return {'node':platform.node(),'model':result.get('model'),'answer':result['choices'][0]['message']['content']}"
    pattern = "^" + re.escape(old) + r"(?:120|340)\)\r?\n" + re.escape(tail) + r"(?=\r?$)"
    new = ("        from oracle_routing_v1.bridge import ask\n"
           "        return ask(http, FUSION, args['prompt'])")
    updated, count = re.subn(pattern, new, text, flags=re.M)
    if count != 1:
        raise ValueError("Bridge changed; review manually")
    compile(updated, str(target), "exec")
    with backup.open("xb") as f:
        f.write(raw)
    with temp.open("xb") as f:
        f.write(updated.encode())
    for item in (backup, temp):
        item.chmod(target.stat().st_mode & 0o777)
    if target.read_bytes() != raw:
        raise ValueError("Concurrent edit")
    os.replace(temp, target)
    print("Bridge installed")


if __name__ == "__main__":
    install()
