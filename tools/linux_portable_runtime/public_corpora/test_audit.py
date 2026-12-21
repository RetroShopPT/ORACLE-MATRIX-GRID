import json,tempfile,unittest
from pathlib import Path
import audit
class AuditTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
    def test_normalization_not_casefold(self):
        self.assertEqual(audit.fingerprint("caf\u00e9\r\nX"),audit.fingerprint("cafe\u0301\nX"))
        self.assertNotEqual(audit.fingerprint("ABC"),audit.fingerprint("abc"))
        self.assertNotEqual(audit.fingerprint("x\n y"),audit.fingerprint("x\n  y"))
    def test_jsonl_duplicate_invalid_missing(self):
        p=self.root/"data.jsonl"
        p.write_text('\n'.join([json.dumps({"query":"hello"}),json.dumps({"query":" hello "}),"invalid",json.dumps({"other":"x"})])+"\n")
        result,seen=audit.scan_jsonl(p,"query")
        self.assertEqual((result["rows"],result["invalid"],result["missing_key"],result["duplicate_exact_key_rows"],len(seen)),(4,1,1,1,1))
    def test_numeric_overlap_detected(self):
        for split in ("train","validation","test"):
            x={"domain":"m68k","operation":"add","a":1,"b":2,"id":"same","split":split}
            (self.root/(split+".jsonl")).write_text(json.dumps(x)+"\n")
        r=audit.synth_audit(self.root)
        self.assertEqual(r["overlap"]["train__test"],{"ids":1,"exact_input_keys":1})
    def test_parquet_fields_and_overlap(self):
        import pyarrow as pa
        import pyarrow.parquet as pq
        p=self.root/"data.parquet"
        pq.write_table(pa.table({"repository_name":["a","a","b"],"func_code_string":["x","x","y"]}),p)
        r,code,repos=audit.scan_parquet(p)
        self.assertEqual((r["rows"],r["duplicate_exact_code_rows"],len(code),len(repos)),(3,1,2,2))
if __name__=="__main__":unittest.main()
