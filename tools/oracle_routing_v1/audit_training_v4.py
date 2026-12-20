"""Aggregate training evidence on WINDOWS-01 without reading prompts or model data."""
import json
from pathlib import Path
from collections import Counter, defaultdict
from statistics import median

root=Path(__file__).resolve().parents[2]
state=root/'olie-specialist-c68k-arm64-v1'
stats=defaultdict(Counter)
seconds=defaultdict(list)
invalid=0
for path in (state/'runs').glob('*/report.json'):
    try:
        r=json.loads(path.read_bytes())
        d=r['domain']
        data=Counter(reports=1,updates=int(r['optimizer_updates']),
                     saved=int(r['adapter_saved']),promoted=int(r['promoted']),
                     replay=int(bool(r.get('practice_replay_ids'))))
        seconds[d].append(float(r['seconds']))
        stats[d].update(data)
    except (OSError,ValueError,TypeError,KeyError):
        invalid+=1
for d in stats:
    stats[d]['median_seconds']=round(median(seconds[d]),2)
print(json.dumps(dict(domains=stats,invalid=invalid,
    scheduler=json.loads((state/'scheduler-status.json').read_bytes())['recent'][-2:])))
