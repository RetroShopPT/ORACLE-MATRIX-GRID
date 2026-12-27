"""Experimental, read-only validation of a committed single-source scan journal.

A trusted external tip is required. This is structural verification, not
re-evaluation of candidate matches, dataset clearance, or source discovery.
"""
from resumable_overlap import decode, digest, FIELDS, MAX_BATCH, _sha

MAX_RECEIPTS = 8192
MAX_RECEIPT_BYTES = 1024 * 1024

def verify_journal(snapshot, receipts, tip, *, guard=lambda: None):
    if type(receipts) not in (tuple, list) or not 1 <= len(receipts) <= MAX_RECEIPTS or not _sha(tip):
        raise ValueError("journal bounds")
    prior = None
    cursor = rows = 0
    exact = numeric = frozenset()
    complete = False
    for raw in receipts:
        guard()
        if complete or type(raw) is not bytes or len(raw)>MAX_RECEIPT_BYTES:
            raise ValueError("journal receipt")
        p = decode(raw)
        if type(p) is not dict or set(p)!=FIELDS:
            raise ValueError("journal schema")
        if any(type(p[k]) is not type(v) or p[k]!=v for k,v in snapshot.identity.items()):
            raise ValueError("journal scope")
        if p["previous_sha256"] != prior:
            raise ValueError("journal predecessor")
        end,n=p["next_line"],p["rows"]
        if type(end) is not int or type(n) is not int or not cursor<=end<=len(snapshot.lines) or end-cursor>MAX_BATCH:
            raise ValueError("journal cursor")
        if end==cursor and not (prior is None and len(snapshot.lines)==0):
            raise ValueError("journal no progress")
        if type(p["complete"]) is not bool or p["complete"]!=(end==len(snapshot.lines)) or p["clearance"] is not False:
            raise ValueError("journal flags")
        count=0
        for i in range(cursor,end):
            if (i-cursor)%256==0:guard()
            if snapshot.lines[i].strip():count+=1
        if n!=rows+count:
            raise ValueError("journal row count")
        sets=[]
        for field,old in (("exact",exact),("numeric",numeric)):
            v=p[field]
            if type(v) is not list or any(type(x) is not str or x not in snapshot.ids for x in v) or v!=sorted(set(v)):
                raise ValueError("journal match set")
            new=frozenset(v)
            if not old<=new or (count==0 and old!=new):
                raise ValueError("journal match regression")
            sets.append(new)
        exact,numeric=sets
        cursor,rows,complete=end,n,p["complete"]
        prior=digest(raw)
    guard()
    if prior!=tip:raise ValueError("journal tip")
    return {"receipts":len(receipts),"next_line":cursor,"rows":rows,"complete":complete,
            "exact_rejected":len(exact),"numeric_rejected":len(numeric),
            "combined_rejected":len(exact|numeric),"clearance":False}
