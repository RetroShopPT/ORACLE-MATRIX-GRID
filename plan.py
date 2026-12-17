#!/usr/bin/env python3
"""Generate a non-executing review queue from the inventory."""
import argparse, datetime as dt, json
from pathlib import Path
from orchestrator import ROOT, atomic

def make_plan(inv):
    observed=dt.datetime.fromisoformat(inv["observed_at"])
    now=dt.datetime.now(dt.timezone.utc)
    fresh=dt.timedelta(0)<=now-observed<=dt.timedelta(minutes=15)
    blocked=not fresh or inv["host"]["gate"]["heavy_builds"]=="blocked"
    repos={r["repo"].lower():r for r in inv["repositories"]}
    tasks=[]
    if blocked:
        tasks.append({"priority":0,"kind":"host-review","project":"Mac","action":"Refresh metrics and resolve resource gate before heavy builds"})
    if inv["warnings"] or inv["unmatched_checkouts"]:
        tasks.append({"priority":1,"kind":"mapping-review","project":"Workspace","action":"Review unresolved Git metadata and unmatched checkouts without editing them"})
    for stream in inv["streams"]:
        name=stream["name"]; key=(stream["repo"] or "").lower(); repo=repos.get(key)
        if not repo:
            p,k,a=1,"repository-review","Confirm repository mapping"
        elif repo["archived"]:
            p,k,a=1,"archive-review","Confirm whether this archived repository is still relevant"
        elif not repo["checkouts"]:
            p,k,a=2,"checkout-review","Locate existing checkout; do not clone automatically"
        else:
            p,k,a=3,"recipe-review","Confirm branch, dependencies, approved test recipe and evidence requirements"
        tasks.append({"priority":p,"kind":k,"project":name,"action":a})
    tasks.sort(key=lambda t:(t["priority"],t["project"].casefold()))
    return {"schema":1,"inventory_at":inv["observed_at"],"fresh":fresh,"builds":"blocked" if blocked else "review_required","mode":"review_only","tasks":tasks}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory",type=Path,default=ROOT/"state/inventory.json")
    parser.add_argument("--output",type=Path,default=ROOT/"state/PLAN.md")
    a=parser.parse_args()
    plan=make_plan(json.loads(a.inventory.read_text()))
    lines=["# XTREME — Review queue","","Mode: review only","Heavy builds: "+plan["builds"],"Inventory: "+plan["inventory_at"],"","| Order | Project | Next action |","|---:|---|---|"]
    for i,t in enumerate(plan["tasks"],1):
        lines.append(f"| {i} | {t['project']} | {t['action']} |")
    atomic(a.output,"\n".join(lines)+"\n")
    print(json.dumps({"tasks":len(plan["tasks"]),"builds":plan["builds"],"fresh":plan["fresh"]}))
if __name__=="__main__": main()

