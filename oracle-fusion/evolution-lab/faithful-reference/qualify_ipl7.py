"""Qualify paired IPL7 acknowledgement experiment, not model or runtime scores."""
import argparse
import hashlib
import json
import re
from pathlib import Path

HEAD=re.compile(r"scenarios=(\d+) ack_enabled=([01]) ack_good=(\d+)")
ROW=re.compile(r"phase=(first|held|rearm) total=(\d+) sync=(\d+) moira=(\d+) raw=(\d+) hook=(\d+) post=(\d+) mask_rule=(\d+) edge_rule=(\d+) agreement=(\d+)")
N=2240
FIELDS=("total","sync","moira","raw","hook","post","mask_rule","edge_rule","agreement")
REG_IRQ={
"eligible=0 unique=2240 synchronized=2240 moira=2240 baseline=2240 candidate=2240 hook=2240 post=2240",
"eligible=1 unique=1344 synchronized=1344 moira=1344 baseline=0 candidate=1344 hook=1344 post=1344"}
REG_TRACE={
"T=0 unique=512 moira_first_boundary=512 moira=512 musashi=512 agreement=512",
"T=1 unique=512 moira_first_boundary=512 moira=512 musashi=512 agreement=512"}

def parse(txt,on):
    head=[]; rows={}; diagnostics=[]
    for line in txt.splitlines():
        if line.startswith("scenarios="):
            m=HEAD.fullmatch(line)
            if not m:raise ValueError("malformed header")
            head.append(tuple(map(int,m.groups())))
        elif line.startswith("phase="):
            m=ROW.fullmatch(line)
            if not m or m[1] in rows:raise ValueError("malformed or duplicate phase")
            rows[m[1]]=dict(zip(FIELDS,map(int,m.groups()[1:])))
        elif line.startswith("difference phase="):
            diagnostics.append(line.split()[1])
    if head!=[(N,int(on),N if on else 0)] or set(rows)!={"first","held","rearm"}:
        raise ValueError("wrong header or phases")
    if diagnostics!=([] if on else ["phase=held","phase=rearm"]):
        raise ValueError("unexpected counterexample")
    for phase,r in rows.items():
        first=phase=="first"; held=phase=="held"
        good=on or first
        values=(N,N if on or first or held else 0,N,N if on and held else 0,
                N if good else 0,N if good else 0,1792 if first else N if held else 0,N,N if good else 0)
        if tuple(r.values())!=values:raise ValueError("phase not qualified: "+phase)
    return rows

def qualify(off,on,irq,trace,move):
    b,c=parse(off,False),parse(on,True)
    ir=[x for x in irq.splitlines() if x.startswith("eligible=")]
    tr=[x for x in trace.splitlines() if x.startswith("T=")]
    if len(ir)!=2 or set(ir)!=REG_IRQ:raise ValueError("IRQ regression")
    if len(tr)!=2 or set(tr)!=REG_TRACE:raise ValueError("trace regression")
    if move.strip()!="unique=8192 moira=8192 musashi=8192":raise ValueError("MOVE.B regression")
    return dict(unique_scenarios=N,phase_checks=3*N,
                baseline_qualified_states=sum(x["hook"] for x in b.values()),
                candidate_qualified_states=sum(x["hook"] for x in c.values()),
                baseline_mask_rule=sum(x["mask_rule"] for x in b.values()),
                candidate_edge_rule=sum(x["edge_rule"] for x in c.values()),
                baseline=b,candidate=c,ack_exactly_two=N,
                regression_irq=3584,regression_trace=1024,regression_move_byte=8192,
                runtime_changed=False,training=False,promoted=False,
                scope="MC68000 supervisor T=0, masked prior IPL, stable held 7 with repeated setter, sampled release/reassert; no RTE or physical timing")

NAMES=("matched-off-result.txt","on-result.txt","irq_boundary_witness-result.txt","nop_trace_witness-result.txt","move_byte_witness-result.txt")
def run(path):
    raw=[(Path(path)/n).read_bytes() for n in NAMES]
    result=qualify(*(x.decode("utf-8-sig") for x in raw))
    result["input_sha256"]=dict(zip(NAMES,[hashlib.sha256(x).hexdigest() for x in raw]))
    return result

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("folder",type=Path)
    print(json.dumps(run(p.parse_args().folder),sort_keys=True))
