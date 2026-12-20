"""Hourly local snapshot with one CPU-only retrieval evaluation per UTC day."""
import datetime as dt
import json, os, subprocess, sys
from pathlib import Path
base=Path(__file__).resolve().parent
root=base.parents[1]
state=base/'local-state-v4'
state.mkdir(exist_ok=True)
now=dt.datetime.now(dt.timezone.utc)
def save(p,obj):
    tmp=p.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj,ensure_ascii=True,indent=2),encoding='utf8')
    os.replace(tmp,p)
def run(script,*args):
    return subprocess.run([sys.executable,'-B',str(base/script),*args],cwd=base,
        capture_output=True,check=True,timeout=180,creationflags=getattr(subprocess,'BELOW_NORMAL_PRIORITY_CLASS',0)).stdout
report={'utc':now.isoformat(),'alerts':[]}
def check():
    report['checks']=json.loads(run('local_checks_v4.py','status'))
    report['training']=json.loads(run('audit_training_v4.py'))
    if report['training']['invalid']: report['alerts'].append('invalid_training_reports')
    checks=report['checks']
    if not checks['latest'] or not checks['latest'][1]['ok']: report['alerts'].append('review_checks')
    if checks['paused'] or (root/'olie-technical-v21'/'PAUSE').exists():
        report['retrieval']='paused'
        return
    if not checks['latest'] or not checks['latest'][1]['ok']:return
    f=state/'last-search.json'
    if f.exists():
        last=json.loads(f.read_bytes())
        if last['day']==now.date().isoformat():
            report['retrieval']=last
            return
    if (root/'xld'/'oracle_inference_active.json').exists():
        report['retrieval']='deferred'
        return
    scores=json.loads(run('daily_search.py').splitlines()[-1])
    if len(scores)!=4 or not all(type(v)==int and 0<=v<=20 for v in scores):raise ValueError('scores')
    last={'day':now.date().isoformat(),'baseline':scores[:2],'hybrid':scores[2:]}
    save(f,last)
    report['retrieval']=last
try:
    check()
    result=report.get('retrieval')
    if isinstance(result,dict) and result['hybrid']!=[20,20]:report['alerts'].append('review_retrieval')
except Exception as exc:
    report['alerts'].append(type(exc).__name__)
save(state/'latest-monitor.json',report)
save(state/('monitor-%02d.json'%(int(now.timestamp()/3600)%168)),report)
sys.exit(int(bool(report['alerts'])))
