"""Read-only measured, bounded activity history. Not an intelligence score."""
import sqlite3
from pathlib import Path
SERIES=(
 ("coordination.sqlite3","SELECT date(created) AS day,count(*) FROM knowledge GROUP BY day ORDER BY day DESC LIMIT 30","Knowledge notes"),
 ("plugin-learning.sqlite3","SELECT date(observed) AS day,count(*) FROM observations GROUP BY day ORDER BY day DESC LIMIT 30","Tool observations"),
 ("self-evolution.sqlite3","SELECT date(bucket*3600,'unixepoch') AS day, count(*) FROM cycles GROUP BY day ORDER BY day DESC LIMIT 30","Evolution cycles"),
 ("continuous-learning.sqlite3","SELECT date(ts) AS day,count(*) FROM host_samples GROUP BY day ORDER BY day DESC LIMIT 30","Host samples"),
 ("continuous-learning.sqlite3","SELECT date(finished) AS day,count(*) FROM job_outcomes WHERE status='succeeded' GROUP BY day ORDER BY day DESC LIMIT 30","Successful local jobs"))
def collect_history(state):
    rows=[]
    for name,sql,metric in SERIES:
        p=Path(state)/name
        if not p.is_file():continue
        try:
            c=sqlite3.connect(p.resolve().as_uri()+"?mode=ro",uri=True,timeout=2)
            try:
                for day,count in c.execute(sql):
                    if day and type(count) is int and count>=0:rows.append(dict(day=day,metric=metric,count=count))
            finally:c.close()
        except sqlite3.Error:continue
    return sorted(rows,key=lambda x:(x["day"],x["metric"]))
