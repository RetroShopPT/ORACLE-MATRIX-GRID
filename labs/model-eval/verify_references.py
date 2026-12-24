"""Independent arithmetic verification of the private generated evaluation rows."""
import json,re,struct
from pathlib import Path
from model_probe import cases,fingerprint
data=json.loads(Path("result.json").read_text())
rows=cases(data["seed"])
assert fingerprint(rows)==data["suite_sha256"]
for row in rows:
    p=row["prompt"]
    h=re.findall(r"0x([0-9A-F]+)",p)
    if "EXT.W" in p or "SXTB" in p:
        val=struct.unpack("b",bytes.fromhex(h[0]))[0]
    elif "BRA.B" in p:
        val=int(h[2],16)+int.from_bytes(bytes.fromhex(h[1]),"big",signed=True)
    elif "LSR" in p:
        shift=int(re.search(r"#(\d+)",p).group(1))
        val=int(h[0],16)//(2**shift)
    elif row["domain"]=="programming":
        a,b=map(int,re.search(r"\((\d+) \^ (\d+)\)",p).groups())
        val=sum(2**i for i in range(5) if (a//2**i)%2!=(b//2**i)%2)
    elif row["domain"]=="pt":
        a,b=map(int,re.findall(r"\b\d+\b",p))
        val=sum(a for _ in range(b))
    else:raise AssertionError("unknown case")
    assert str(val)==row["expected"],row["id"]
print(f"{len(rows)}/{len(rows)} independently calculated references match; suite hash verified")
