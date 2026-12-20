from pathlib import Path
import subprocess,sys,json,os,time
B=Path(__file__).resolve().parent
L=B/'lab47'
def paused():
    return (B/'PAUSE').exists() or (B.parent/'olie-specialist-c68k-arm64-v1/PAUSE').exists()
if paused():sys.exit()
os.environ.update(MLFLOW_ENABLE_TELEMETRY='false',OMP_NUM_THREADS='1')
if 'metrics' in sys.argv:
    import mlflow
    mlflow.set_tracking_uri('sqlite:///'+(L/'metrics.sqlite').as_posix())
    mlflow.set_experiment('OLIE47')
    with mlflow.start_run():
        mlflow.log_metrics(json.loads(sys.stdin.read()))
    sys.exit()
metrics={}
for task in ('tools47','audit47','rtl47','coco47','memory47'):
    if paused():sys.exit()
    with (L/(task+'.log')).open('wb') as log:
        try:
            rc=subprocess.run([sys.executable,'-B',task+'.py'],cwd=B,stdout=log,stderr=subprocess.STDOUT,timeout=90,creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS).returncode
        except subprocess.TimeoutExpired:rc=124
    metrics[task]=int(rc==0)
if metrics['audit47']:
    rows=json.loads((L/'evaluation.json').read_bytes())['external']
    metrics.update(matched=sum(v[0] for v in rows.values()),failed=sum(v[1] for v in rows.values()))
with (L/'metrics.log').open('w') as log:
    metrics['tracking']=int(subprocess.run([B.parent/'mlflow-runtime/Scripts/python.exe','-B',__file__,'metrics'],input=json.dumps(metrics),text=True,stdout=log,stderr=subprocess.STDOUT,timeout=105).returncode==0)
(L/'maintenance.json').write_text(json.dumps(dict(time=time.time(),metrics=metrics)))
sys.exit(int(not all(metrics[k] for k in ('tools47','audit47','rtl47','coco47','memory47','tracking')) or metrics.get('failed',0)>0))
