"""Baseline experiment: pinned outer bytes and METADATA sidecar only."""
import io, zipfile
from wheel_fixture import sha, META

def baseline(data,pin):
    if len(data)!=pin.size or sha(data)!=pin.sha256: return False
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            return sha(z.read(META))==pin.metadata_sha256
    except (OSError,ValueError,KeyError,zipfile.BadZipFile):
        return False

if __name__=="__main__":
    import json,time
    from wheel_fixture import VALID,INVALID,make
    fixtures=[(n,*make(n)) for n in VALID+INVALID]
    started=time.perf_counter()
    outcomes={n:baseline(data,pin) for n,data,pin in fixtures}
    print(json.dumps({"valid_accepted":sum(outcomes[n] for n in VALID),
                      "invalid_rejected":sum(not outcomes[n] for n in INVALID),
                      "invalid_accepted":sum(outcomes[n] for n in INVALID),
                      "cases":len(fixtures),"seconds":time.perf_counter()-started,
                      "outcomes":outcomes},sort_keys=True))
