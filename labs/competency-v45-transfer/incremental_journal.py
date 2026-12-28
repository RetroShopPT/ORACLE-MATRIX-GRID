"""Experimental incremental structural verifier for one immutable snapshot.

State is in-memory only. On restart replay the independently pinned full
journal; no serialized or caller-supplied prefix state is trusted. This does
not verify the matching algorithm's truth or provide dataset clearance.
"""
from resumable_overlap import decode, digest, FIELDS, MAX_BATCH, _sha
from overlap_journal import MAX_RECEIPTS, MAX_RECEIPT_BYTES

class IncrementalJournal:
    def __init__(self, snapshot):
        self._identity = dict(snapshot.identity)
        self._lines = tuple(snapshot.lines)
        self._ids = frozenset(snapshot.ids)
        # cursor, rows, exact, numeric, complete, tip, receipts
        self._state = (0,0,frozenset(),frozenset(),False,None,0)

    def append(self, raw, tip, *, guard=lambda: None):
        """Check next receipt against the verified prefix and external pin.

        On any failure (including guard interruption), state is unchanged.
        Caller must publish/read back the receipt before accepting its tip;
        this helper itself never writes a file or acquires a lease.
        """
        cursor, rows, exact, numeric, complete, prior, receipts = self._state
        guard()
        if complete or receipts>=MAX_RECEIPTS or type(raw) is not bytes or len(raw)>MAX_RECEIPT_BYTES:
            raise ValueError("journal receipt")
        if not _sha(tip) or digest(raw)!=tip:
            raise ValueError("journal tip")
        p=decode(raw)
        if type(p) is not dict or set(p)!=FIELDS:
            raise ValueError("journal schema")
        if any(type(p[k]) is not type(v) or p[k]!=v for k,v in self._identity.items()):
            raise ValueError("journal scope")
        if p["previous_sha256"]!=prior:
            raise ValueError("journal predecessor")
        end,n=p["next_line"],p["rows"]
        if type(end) is not int or type(n) is not int or not cursor<=end<=len(self._lines) or end-cursor>MAX_BATCH:
            raise ValueError("journal cursor")
        if end==cursor and not (prior is None and len(self._lines)==0):
            raise ValueError("journal no progress")
        if type(p["complete"]) is not bool or p["complete"]!=(end==len(self._lines)) or p["clearance"] is not False:
            raise ValueError("journal flags")
        count=0
        for i in range(cursor,end):
            if (i-cursor)%256==0:guard()
            if self._lines[i].strip():count+=1
        if n!=rows+count:raise ValueError("journal row count")
        sets=[]
        for field,old in (("exact",exact),("numeric",numeric)):
            v=p[field]
            if type(v) is not list or any(type(x) is not str or x not in self._ids for x in v) or v!=sorted(set(v)):
                raise ValueError("journal match set")
            new=frozenset(v)
            if not old<=new or (count==0 and old!=new):raise ValueError("journal match regression")
            sets.append(new)
        guard()
        self._state=(end,n,*sets,p["complete"],tip,receipts+1)
        return self.summary()

    def summary(self):
        cursor,rows,exact,numeric,complete,tip,receipts=self._state
        return dict(receipts=receipts,next_line=cursor,rows=rows,complete=complete,
                    exact_rejected=len(exact),numeric_rejected=len(numeric),
                    combined_rejected=len(exact|numeric),clearance=False)

    @property
    def tip(self):
        return self._state[5]
