"""Public synthetic protocol-4 witnesses; no real inference or holdout."""
import contextlib
import copy
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import model_probe as probe
from compare_reports import compare
from probe_checkpoint import ProbeCheckpoint
from test_gpu_residency import COLD, FULL
from test_residency_contract import IDENT, PIN, SEED, Wire
from test_resumable_probe import Pause, pause_after, Response


# These all used to pass checkpoint validation and paired report validation.
MUTATIONS = {
    "stop_flag_conflict": lambda r: r.update(finish="length"),
    "diagnostic_conflict": lambda r: r.update(correct=False, diagnostic="incomplete"),
    "transport_error": lambda r: r.update(error="TimeoutError"),
    "missing_total": lambda r: r.pop("total_ms"),
    "impossible_ttft": lambda r: r.update(ttft_ms=r["total_ms"]+1),
}


def run(path, wire, sequence, guard=lambda: None):
    obs=iter(sequence)
    with ProbeCheckpoint(path,IDENT) as cp, contextlib.redirect_stdout(io.StringIO()), patch.object(
            probe.urllib.request,"build_opener",return_value=wire):
        return probe.run("http://127.0.0.1:12345","test","ollama",SEED,guard,
                         checkpoint=cp,keep_alive_s=30,observe_processes=lambda:next(obs))


class TerminalEvidenceTests(unittest.TestCase):
    def test_persisted_prefix_rejected_before_dispatch(self):
        for name,mutate in MUTATIONS.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as d:
                path=Path(d)/"probe.db"
                wire=Wire()
                with self.assertRaises(Pause):
                    run(path,wire,[COLD,FULL],guard=pause_after(1))
                with ProbeCheckpoint(path,IDENT) as cp:
                    row=json.loads(cp.db.execute("select row_json from cases").fetchone()[0])
                    mutate(row)
                    with cp.db:cp.db.execute("update cases set row_json=?",(json.dumps(row),))
                # Enough telemetry to resume all remaining cases in the old
                # implementation: count any new calls as a failure.
                with self.assertRaises(ValueError):
                    run(path,wire,[COLD]+[FULL]*45)
                self.assertEqual(len(wire.calls),1)
                with ProbeCheckpoint(path,IDENT) as cp:
                    self.assertEqual(cp.db.execute("select count(*) from cases").fetchone()[0],1)

    def test_strict_report_rejects_same_mutations(self):
        with tempfile.TemporaryDirectory() as d:
            base=run(Path(d)/"probe.db",Wire(),[COLD]+[FULL]*47)
        for name,mutate in MUTATIONS.items():
            with self.subTest(name=name):
                bad=copy.deepcopy(base)
                mutate(bad["rows"][0])
                bad["correct"]=sum(x["correct"] for x in bad["rows"])
                with self.assertRaises(ValueError):
                    compare(base,bad,expected_suite_sha256=PIN)

    def test_real_partial_and_empty_terminal_are_not_transport_errors(self):
        class MixedWire(Wire):
            def open(self, request, timeout):
                result=super().open(request,timeout)
                if len(self.calls)==1:
                    return Response([b'{"message":{"thinking":"fixture reasoning"}}',
                                     b'{"done":true,"done_reason":"stop","eval_count":1,"eval_duration":1000000}'])
                if len(self.calls)==2:
                    return Response([b'{"message":{"content":"1"}}',
                                     b'{"done":true,"done_reason":"length","eval_count":1,"eval_duration":1000000}'])
                return result
        with tempfile.TemporaryDirectory() as d:
            a=run(Path(d)/"probe.db",MixedWire(),[COLD]+[FULL]*47)
        result=compare(a,a,expected_suite_sha256=PIN)
        self.assertEqual((a["correct"],a["complete"]),(22,23))
        self.assertEqual(result["final_answer_coverage"]["candidate"]["empty_stop"],1)
        self.assertEqual(result["final_answer_coverage"]["candidate"]["non_stop"],1)

    def test_resumed_valid_prefix_keeps_accuracy_without_latency(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"probe.db";wire=Wire()
            with self.assertRaises(Pause):
                run(path,wire,[COLD,FULL],guard=pause_after(1))
            report=run(path,wire,[COLD]+[FULL]*45)
            result=compare(report,report,expected_suite_sha256=PIN)
            self.assertEqual(report["correct"],24)
            self.assertEqual(report["sessions"],2)
            self.assertEqual(result["paired_total"]["pairs"],0)
            self.assertEqual(len(wire.calls),24)
            bad=copy.deepcopy(report)
            bad["rows"][0]["total_ms"]=1
            with self.assertRaises(ValueError):
                compare(report,bad,expected_suite_sha256=PIN)


if __name__=="__main__":
    unittest.main()
