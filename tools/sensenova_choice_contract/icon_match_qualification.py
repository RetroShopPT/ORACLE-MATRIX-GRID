"""Frozen synthetic icon-matching qualification; evaluation only, no training.
Run offline by default. Optional native evaluation uses the existing lease-aware
SenseNova runner; never changes production flags or invokes external actions.
"""
from __future__ import annotations
import base64, hashlib, json, math, statistics, struct, time, zlib
from dataclasses import dataclass

W,H=384,192
OPTIONS=("left","middle","right","none")
QUESTION="match"
# Exact frozen patterns. Different scale, location and polarity-independent task.
PATTERNS=(
    ("110","010","011"),
    ("011","010","110"),
    ("101","111","001"),
    ("100","111","101"),
    ("111","101","100"),
    ("001","111","101"),
)
# Pattern indices: reference, bottom options, expected unique match or none.
SPECS=(
    ("match-left",0,(0,1,2),"left"),
    ("match-middle",2,(5,2,3),"middle"),
    ("match-right",4,(3,1,4),"right"),
    ("absent-a",1,(0,2,5),"none"),
    ("duplicate-a",3,(3,1,3),"none"),
    ("duplicate-b",5,(2,5,5),"none"),
)
# Positions are from a fixed screenshot layout, not case identity.
REGIONS=((144,4,240,94),(7,97,125,189),(133,97,251,189),(259,97,377,189))

@dataclass(frozen=True)
class Case:
    name:str
    expected:str
    rgb:bytes
    request:bytes

def render(spec):
    name,ref,choices,expected=spec
    pixels=bytearray((245,245,245)*(W*H))
    for j,(box,p) in enumerate(zip(REGIONS,(ref,*choices))):
        x0,y0,x1,y1=box
        # Variable cell/gap; normalize relative distribution rather than exact template.
        step=(17,20,19,21)[j]
        cell=step-4
        cx=(x0+x1)//2;cy=(y0+y1)//2
        origin_x=cx-(2*step+cell)//2
        origin_y=cy-(2*step+cell)//2
        for row,line in enumerate(PATTERNS[p]):
            for col,active in enumerate(line):
                if active=="1":
                    for y in range(origin_y+row*step,origin_y+row*step+cell):
                        start=(y*W+origin_x+col*step)*3
                        pixels[start:start+cell*3]=bytes((15,15,15))*cell
    return bytes(pixels)

def png(rgb):
    if len(rgb)!=W*H*3:raise ValueError("rgb_size")
    def chunk(tag,data):
        return struct.pack(">I",len(data))+tag+data+struct.pack(">I",zlib.crc32(tag+data))
    scan=b"".join(b"\0"+rgb[y*W*3:(y+1)*W*3] for y in range(H))
    return b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",W,H,8,2,0,0,0))+chunk(b"IDAT",zlib.compress(scan))+chunk(b"IEND",b"")

def request(rgb):
    return json.dumps({"state":"A reference icon is centred in the TOP row. Three candidate icons are in the BOTTOM row, left, middle and right. Compare their black-square arrangements, ignoring their size.",
      "images":["data:image/png;base64,"+base64.b64encode(png(rgb)).decode("ascii")],
      "questions":{QUESTION:{"type":"choice","instructions":"Which SINGLE bottom icon has exactly the same arrangement of black squares as the top reference? Do not rotate or mirror. If none matches or more than one matches, choose none.",
      "criteria":{"left":"Left","middle":"Middle","right":"Right","none":"No unique match"}}}},separators=(",",":"),allow_nan=False).encode("utf-8")

def cases():
    return tuple(Case(s[0],s[3],rgb,request(rgb)) for s in SPECS for rgb in (render(s),))

def _read_pattern(rgb,box):
    # Independent pixel method: connected dark row/column bands; normalize geometry.
    x0,y0,x1,y1=box
    dark={(x,y) for y in range(y0,y1) for x in range(x0,x1) if max(rgb[(y*W+x)*3:(y*W+x)*3+3])<64}
    if not dark:return None
    def bands(values):
        groups=[]
        for i in sorted(set(values)):
            if not groups or i>groups[-1][-1]+1:groups.append([i])
            else:groups[-1].append(i)
        return groups
    xs=bands(x for x,y in dark);ys=bands(y for x,y in dark)
    # This controlled fixture family occupies every row and column; fail closed otherwise.
    if len(xs)!=3 or len(ys)!=3:return None
    return tuple("".join("1" if (col[len(col)//2],row[len(row)//2]) in dark else "0" for col in xs) for row in ys)

def baseline(rgb):
    if len(rgb)!=W*H*3:raise ValueError("rgb_size")
    ref,*choices=(_read_pattern(rgb,b) for b in REGIONS)
    if ref is None or any(x is None for x in choices):return None
    matches=[OPTIONS[i] for i,x in enumerate(choices) if x==ref]
    return matches[0] if len(matches)==1 else "none"

def manifest():
    rows=[{"name":c.name,"expected":c.expected,"request_sha256":hashlib.sha256(c.request).hexdigest(),"rgb_sha256":hashlib.sha256(c.rgb).hexdigest()} for c in cases()]
    return {"schema":1,"scope":"synthetic_holdout_icon_match_evaluation_only","rows":rows,
            "sha256":hashlib.sha256(json.dumps(rows,sort_keys=True,separators=(",",":")).encode()).hexdigest()}

def score(c, native=None, *, clock=time.perf_counter):
    started=clock()
    expected_pixels=baseline(c.rgb)
    baseline_ms=(clock()-started)*1000
    row={"name":c.name,"expected":c.expected,"request_sha256":hashlib.sha256(c.request).hexdigest(),
         "baseline_answer":expected_pixels,"baseline_correct":expected_pixels==c.expected,
         "baseline_ms":round(baseline_ms,3)}
    if native is None:return row
    from choice_contract import validate_choice, candidate_for_simulation
    started=clock()
    result=native(c.request)
    row["native_total_ms"]=round((clock()-started)*1000,3)
    row["native_status"]=result.get("status")
    row["lease_completed"]=result.get("lease_completed",False)
    row["native_metrics"]={k:result[k] for k in ("elapsed_ms","gpu_peak_sampled_mib","gpu_samples","deferred_reason") if k in result}
    if result.get("status")!="completed" or result.get("lease_completed") is not True:
        row.update(native_answer=None,native_correct=None,accepted=False);return row
    evidence=validate_choice(result.get("raw"),QUESTION,OPTIONS)
    chosen=candidate_for_simulation(evidence,confidence_floor=.20,margin_floor=.10)
    row.update(contract_valid=evidence.valid,native_answer=evidence.choice,confidence=evidence.confidence,
               margin=evidence.margin,native_correct=evidence.choice==c.expected if evidence.valid else False,
               accepted=chosen is not None and chosen==expected_pixels and expected_pixels==c.expected)
    return row

def latency(values):
    if not values:return None
    a=sorted(values)
    return {"n":len(a),"p50_ms":statistics.median(a),"p95_nearest_rank_ms":a[math.ceil(.95*len(a))-1]}
