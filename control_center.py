#!/usr/bin/env python3
"""Read-only ORACLE Control Center snapshot and honest release readiness."""
import argparse, datetime as dt, html, json, sqlite3, subprocess
from pathlib import Path
from orchestrator import ROOT, atomic
from monitor import snapshot
from evolution_history import collect_history
from evolution_metrics import collect_metrics
STATE=ROOT/"state"
def read(path,default):
    try: return json.loads(path.read_text())
    except (OSError,ValueError): return default
def query(path,sql):
    if not path.is_file(): return None
    try:
        db=sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True,timeout=2); db.row_factory=sqlite3.Row
        try: return [dict(r) for r in db.execute(sql)]
        finally: db.close()
    except sqlite3.Error: return None
def count(path,table):
    # Table names are fixed internal literals, never user inputs.
    rows=query(path,"SELECT COUNT(*) AS count FROM "+table)
    return rows[0]["count"] if rows else None
def collect():
    policy=read(ROOT/"protocol.json",{}); config=read(ROOT/"config.json",{}); inv=read(STATE/"inventory.json",{})
    h=snapshot()["host"]; coord=STATE/"coordination.sqlite3"; oracle=STATE/"oracle.sqlite3"; q=STATE/"scheduler.sqlite3"; learning=STATE/"host-learning.sqlite3"
    jobs=query(q,"SELECT id,kind,status,finished FROM jobs ORDER BY id DESC LIMIT 10")
    reservations=query(oracle,"SELECT repo,acquired FROM leases ORDER BY acquired")
    try: commit=subprocess.run(["git","-C",str(ROOT),"rev-parse","HEAD"],capture_output=True,check=True,text=True,timeout=5).stdout.strip()
    except (OSError,subprocess.SubprocessError): commit=None
    gates=[
       {"name":"37-section policy","state":"passed" if len(policy.get("sections",[]))==37 else "pending"},
       {"name":"Domain profiles and local host recipes","state":"implemented"},
       {"name":"Persistent scheduler: internal test execution","state":"passed" if any(j["kind"]=="self-test" and j["status"]=="succeeded" for j in (jobs or [])) else "pending"},
       {"name":"Serial project compilation via adapters","state":"blocked" if h.get("compilation_gate",{}).get("status")!="eligible_for_review" else "eligible_for_review"},
       {"name":"Native macOS Control Center","state":"native ARM64 shell compiled, signature verified; visual UI pending"},
       {"name":"Multi-host execution","state":"pending; only one registered host"},
       {"name":"External connector automation","state":"connector-assisted; not autonomous local API"},
       {"name":"Physical hardware and production release validation","state":"project-specific; not verified globally"},
       {"name":"Automatic Drive cloud synchronization","state":"manual RDC export; background access unverified"},
    ]
    reg=read(ROOT/"platform_registry.json",{})
    return {"evolution_metrics":collect_metrics(STATE),"evolution_history":collect_history(STATE),"configured_projects":config.get("streams",[]),"evolution_cycles":count(STATE/"self-evolution.sqlite3","cycles"),"plugin_observations":count(STATE/"plugin-learning.sqlite3","observations"),"platform_engines":reg.get("engines",[]),"generated_at":dt.datetime.now(dt.timezone.utc).isoformat(),"version":policy.get("release"),"commit":commit,"protocol_sections":len(policy.get("sections",[])),"profiles":len(policy.get("profiles",{})),"registered_streams":len(config.get("streams",[])),"repositories":len(inv.get("repositories",[])),"inventory_at":inv.get("observed_at"),"matched_checkouts":inv.get("matched_checkouts"),"host":h,"jobs":jobs,"reservations":reservations,"evidence_count":count(oracle,"evidence"),"dependency_count":count(coord,"dependencies"),"benchmark_count":count(coord,"benchmarks"),"knowledge_count":count(coord,"knowledge"),"handoff_count":count(coord,"handoffs"),"host_recipe_runs":count(learning,"runs"),"capabilities":policy.get("capabilities",{}),"release_gates":gates,"release_ready":False}
def markdown(d):
    lines=["# ORACLE v1 — Control Center", "",f"Observed (UTC): {d['generated_at']}",f"Version: {d['version']}",f"Local commit: {d['commit']}","",f"Protocol sections: {d['protocol_sections']} | Profiles: {d['profiles']} | Streams: {d['registered_streams']} | Repositories: {d['repositories']} | Linked checkouts: {d['matched_checkouts']}",f"Inventory timestamp: {d['inventory_at']}",f"Free disk: {d['host']['free_gib']} GiB | Serial compilation: {d['host'].get('compilation_gate',{}).get('status','unknown')} | Heavy compute/training: {d['host']['gate']['heavy_builds']}","",f"Evidence records: {d['evidence_count']} | Dependencies: {d['dependency_count']} | Benchmarks: {d['benchmark_count']} | Knowledge notes: {d['knowledge_count']} | Handoffs: {d['handoff_count']} | Host recipe runs: {d['host_recipe_runs']}","","## Release readiness","", "| Gate | Status |","|---|---|"]
    lines += [f"| {g['name']} | {g['state']} |" for g in d["release_gates"]]
    lines += ["","## Capabilities","","| Module | Status |","|---|---|"]+[f"| {k} | {v} |" for k,v in d["capabilities"].items()]
    lines+=["","## Universal Intelligence Platform","","| Engine | State | Limit |","|---|---|---|"]+[f"| {x['name']} | {x['state']} | {x['limit']} |" for x in d.get("platform_engines",[])]
    lines+=["","Release candidate only. No unverified global stable claim.",""]
    return "\n".join(lines)
def web(d):
    e=lambda x:html.escape(str(x),quote=True)
    cards=[("Protocol",d["protocol_sections"]),("Profiles",d["profiles"]),("Repositories",d["repositories"]),("Worktrees",d["matched_checkouts"]),("Host observations",d["host_recipe_runs"]),("Evidence",d["evidence_count"]),("Free disk (GiB)",d["host"]["free_gib"])]
    tile="".join(f'<section class="tile"><strong>{e(v)}</strong><span>{e(k)}</span></section>' for k,v in cards)
    gates="".join(f"<tr><td>{e(x['name'])}</td><td>{e(x['state'])}</td></tr>" for x in d["release_gates"])
    jobs="".join(f"<tr><td>{e(x['id'])}</td><td>{e(x['kind'])}</td><td>{e(x['status'])}</td></tr>" for x in (d["jobs"] or [])) or '<tr><td colspan="3">No recorded jobs</td></tr>'
    caps="".join(f"<tr><td>{e(k)}</td><td>{e(v)}</td></tr>" for k,v in d["capabilities"].items())
    engines="".join(f"<tr><td>{e(x['name'])}</td><td>{e(x['state'])}</td><td>{e(x['limit'])}</td></tr>" for x in d.get("platform_engines",[]))
    history=d.get("evolution_history",[]); maximum=max([x["count"] for x in history],default=1) or 1
    chart="".join(f'<tr><td>{e(x["day"])}</td><td>{e(x["metric"])}</td><td><meter min="0" max="{maximum}" value="{x["count"]}"></meter> {x["count"]}</td></tr>' for x in history) or '<tr><td colspan="3">No recorded history</td></tr>'
    quality="".join(f"<tr><td>{e(x['node'])}</td><td>{e(x['label'])}</td><td>{e(x['observed_at'])}</td><td>{e(x['baseline'])} → {e(x['candidate'])} % (n={e(x['total'])})</td></tr>" if x["baseline"] is not None else f"<tr><td>{e(x['node'])}</td><td>{e(x['label'])}</td><td>{e(x['observed_at'])}</td><td>{e(x['value'])} {e(x['unit'])}; passed={e(x['passed'])}</td></tr>" for x in d.get("evolution_metrics",[])) or '<tr><td colspan="4">No measured evaluations imported</td></tr>'
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="refresh" content="120"><title>ORACLE Control Center</title><style>
    :root{{color-scheme:dark;--bg:#10131a;--panel:#1b202c;--fg:#e9edf7;--muted:#a0a9bf;--accent:#a5a9ff}}*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--fg);font:15px system-ui,sans-serif}}main{{max-width:1050px;margin:auto;padding:28px}}header{{border-bottom:1px solid #353d51;padding-bottom:18px}}h1{{font-size:30px;margin:0 0 8px;letter-spacing:-.04em}}h2{{margin:28px 0 12px}}p{{color:var(--muted)}}.tiles{{display:grid;grid-template-columns:repeat(auto-fit,minmax(125px,1fr));gap:10px;margin-top:18px}}.tile{{display:flex;flex-direction:column;gap:8px;background:var(--panel);padding:16px;border-radius:12px}}.tile strong{{font-size:24px;color:var(--accent)}}.tile span{{color:var(--muted)}}table{{border-collapse:collapse;width:100%;background:var(--panel);border-radius:8px;overflow:hidden}}th,td{{text-align:left;padding:10px;border-bottom:1px solid #353d51;overflow-wrap:anywhere;vertical-align:top}}th{{color:var(--muted)}}.notice{{border-left:3px solid #e4a95c;padding:12px 16px;background:#282432}}@media(max-width:600px){{main{{padding:14px}}.tiles{{grid-template-columns:repeat(2,1fr)}}}}
    </style></head><body><main><header><h1>ORACLE Control Center</h1><p>{e(d['version'])} · {e(d['generated_at'])} · local snapshot</p></header><div class="tiles">{tile}</div><h2>AI evolution — recorded activity</h2><p>Daily measured events; not a model accuracy or intelligence score.</p><table><thead><tr><th>UTC day</th><th>Metric</th><th>Observed count</th></tr></thead><tbody>{chart}</tbody></table><h2>AI quality and performance</h2><p>Imported observations by node; separate tests, no cumulative intelligence score. Cold latency includes loading. Missing nodes are not zero.</p><table><thead><tr><th>Node</th><th>Benchmark</th><th>Observed UTC</th><th>Result</th></tr></thead><tbody>{quality}</tbody></table><h2>Release readiness</h2><p class="notice">Release candidate. Serial compilation: {e(d['host'].get('compilation_gate',{}).get('status','unknown'))}. Heavy compute/training: {e(d['host']['gate']['heavy_builds'])}. No automatic stable promotion.</p><table><thead><tr><th>Requirement</th><th>Status</th></tr></thead><tbody>{gates}</tbody></table><h2>Recent jobs</h2><table><thead><tr><th>ID</th><th>Recipe</th><th>Status</th></tr></thead><tbody>{jobs}</tbody></table><h2>Universal Intelligence Platform</h2><table><thead><tr><th>Engine</th><th>Status</th><th>Limit</th></tr></thead><tbody>{engines}</tbody></table><h2>Capabilities</h2><table><thead><tr><th>Module</th><th>Status</th></tr></thead><tbody>{caps}</tbody></table><p>Read-only dashboard. Data refreshes when the Mac monitor writes a new snapshot.</p></main></body></html>"""
def generate(drive=None):
    data=collect(); md=markdown(data); page=web(data)
    from platform_operations import report_lock
    with report_lock():
        atomic(STATE/"CONTROL-CENTER.md",md); atomic(STATE/"control-center.html",page); atomic(STATE/"release-readiness.json",json.dumps(data,indent=2)+"\n")
    if drive:
        path=Path(drive).expanduser()
        if path.name!="XTREME Development Orchestrator" or not path.is_dir(): raise ValueError("Dedicated Drive folder required")
        atomic(path/"CONTROL-CENTER.md",md); atomic(path/"control-center.html",page)
    return data
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("--drive",type=Path); a=p.parse_args(argv)
    d=generate(a.drive); print(json.dumps({"version":d["version"],"sections":d["protocol_sections"],"release_ready":d["release_ready"],"release_gates":d["release_gates"],"local_dashboard":str(STATE/"control-center.html")},ensure_ascii=False,indent=2))
if __name__=="__main__": main()

