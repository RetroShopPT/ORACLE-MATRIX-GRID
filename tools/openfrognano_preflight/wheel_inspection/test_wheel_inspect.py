import io,json,time,unittest,struct
from unittest.mock import patch
import wheel_inspect
from dataclasses import replace
from wheel_fixture import sha
from baseline import baseline
from wheel_fixture import make,VALID,INVALID
from wheel_inspect import inspect,Rejected,Limits

LIMITS=Limits(archive=100_000,unpacked=12_000,member=2048,entries=32,metadata=2048,record=2048)

def decision(data,pin):
    try:
        return True,inspect(io.BytesIO(data),pin,lambda:True,LIMITS)
    except Rejected as exc:
        return False,str(exc)

class TestWheel(unittest.TestCase):
    def test_matrix(self):
        for name in VALID+INVALID:
            with self.subTest(name=name):
                data,pin=make(name)
                accepted,result=decision(data,pin)
                self.assertEqual(accepted,name in VALID,result)
    def test_no_authorization_and_native_inventory(self):
        data,pin=make("valid_native")
        r=inspect(io.BytesIO(data),pin,lambda:True,LIMITS)
        self.assertEqual(r["native_named_members"],["demo_pkg/placeholder.dll"])
        self.assertEqual(r["record_verified_files"],5)
        for k in ("license_approval","build_provenance_verified","wheel_download_authorized","installation_authorized","executed"):
            self.assertIs(r[k],False)
        self.assertEqual(r["license_path_status"],"declared_paths_present")
    def test_legacy_not_clearance(self):
        data,pin=make("valid_legacy_metadata")
        r=inspect(io.BytesIO(data),pin,lambda:True,LIMITS)
        self.assertEqual(r["license_path_status"],"legacy_review_required")
    def test_cancel(self):
        data,pin=make("valid")
        for allowed_calls in (0,1,7,15,25):
            with self.subTest(allowed_calls=allowed_calls):
                calls=0
                def guard():
                    nonlocal calls
                    calls+=1
                    return calls<=allowed_calls
                with self.assertRaisesRegex(Rejected,"deferred"):
                    inspect(io.BytesIO(data),pin,guard,LIMITS)
    def test_budget(self):
        data,pin=make("valid")
        for limits in (Limits(archive=10),Limits(unpacked=10),Limits(member=10),
                       Limits(entries=2),Limits(central_directory=10),Limits(metadata=5),Limits(record=5)):
            with self.subTest(limits=limits),self.assertRaises(Rejected):
                inspect(io.BytesIO(data),pin,lambda:True,limits)
    def test_central_directory_forgery(self):
        data,pin=make("valid")
        marker=data.rfind(b"PK\x05\x06")
        cases={"trailing_data":data+b"trailing"}
        for label,offset,value in (("disk",4,1),("zip64_entries",8,65535),
                                  ("count_mismatch_disk",8,2),("count_mismatch_actual",8,2)):
            modified=bytearray(data)
            struct.pack_into("<H",modified,marker+offset,value)
            if label in ("zip64_entries","count_mismatch_actual"):
                struct.pack_into("<H",modified,marker+10,value)
            cases[label]=bytes(modified)
        for label,b in cases.items():
            with self.subTest(label=label),self.assertRaises(Rejected):
                inspect(io.BytesIO(b),replace(pin,size=len(b),sha256=sha(b)),lambda:True,LIMITS)
    def test_changed_stream_after_read(self):
        data,pin=make("valid")
        original=wheel_inspect.archive_check
        calls=0
        def changed(stream,pin,limits,allowed):
            nonlocal calls
            calls+=1
            if calls==2:
                stream.seek(0)
                stream.write(b"ZZ")
            return original(stream,pin,limits,allowed)
        with patch.object(wheel_inspect,"archive_check",changed):
            with self.assertRaisesRegex(Rejected,"archive_digest"):
                inspect(io.BytesIO(data),pin,lambda:True,LIMITS)
        self.assertEqual(calls,2)

def benchmark():
    fixtures=[(n,*make(n)) for n in VALID+INVALID]
    out={}
    for label,check in (("baseline",lambda d,p:(baseline(d,p),None)),("candidate",decision)):
        t=time.perf_counter(); results={n:check(d,p) for n,d,p in fixtures}
        elapsed=time.perf_counter()-t
        out[label]={"cases":len(fixtures),"valid_accepted":sum(results[n][0] for n in VALID),
                    "invalid_rejected":sum(not results[n][0] for n in INVALID),
                    "invalid_accepted":sum(results[n][0] for n in INVALID),"seconds":elapsed,
                    "reasons":{n:results[n][1] for n in INVALID if not results[n][0]}}
    assert out["candidate"]["valid_accepted"]==len(VALID) and out["candidate"]["invalid_accepted"]==0
    return out

if __name__=="__main__":
    print(json.dumps(benchmark(),sort_keys=True))
