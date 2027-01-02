"""Public synthetic fixtures: terminal response is not a delivered answer."""
import copy
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import model_probe as probe
from probe_checkpoint import ProbeCheckpoint
from test_comparison_contract import fixture, pinned_compare
from test_resumable_probe import MockOllama, Response


class ThinkingOllama(MockOllama):
    def open(self, request, timeout):
        data = json.loads(request.data)
        prompt = data["messages"][0]["content"]
        self.calls.append(prompt)
        answer = self.by_prompt[prompt]
        n = len(self.calls)
        chunks = [{"message": {"thinking": "synthetic reasoning, not answer"}}]
        if n == 2:
            chunks.append({"message": {"content": "   "}})
        elif n > 2:
            chunks.append({"message": {"content": answer}})
        chunks.append({"done": True, "done_reason": "length" if n == 3 else "stop",
                       "eval_count": 8, "eval_duration": 10000000})
        return Response([json.dumps(chunk).encode() for chunk in chunks])


class VisibleCompletionTest(unittest.TestCase):
    def test_same_probe_thinking_only_and_whitespace(self):
        seed = 907
        identity = dict(node="fixture", engine_revision="fixture-v1",
                        model_revision="a"*64, device="fixture",
                        execution_config="fixed")
        reports = []
        with tempfile.TemporaryDirectory() as d:
            for i, cls in enumerate((MockOllama, ThinkingOllama)):
                mock = cls(probe.cases(seed))
                with ProbeCheckpoint(Path(d)/f"{i}.sqlite3", identity) as cp:
                    with contextlib.redirect_stdout(io.StringIO()), patch.object(
                        probe.urllib.request, "build_opener", return_value=mock):
                        reports.append(probe.run("http://127.0.0.1:12345",
                            "fixture", "ollama", seed, lambda: None, checkpoint=cp))
                self.assertEqual(len(mock.calls), 24)
        from compare_reports import compare
        before, after = reports
        result = compare(before, after, expected_suite_sha256=probe.fingerprint(probe.cases(seed)))
        self.assertEqual((result["baseline_complete"], result["candidate_complete"]), (24,23))
        self.assertEqual((result["baseline_correct"], result["candidate_correct"]), (24,21))
        c = result["final_answer_coverage"]
        self.assertEqual(c["baseline"]["visible_stop"],24)
        self.assertEqual(c["candidate"]["visible_stop"],21)
        self.assertEqual(c["candidate"]["empty_stop"],2)
        self.assertEqual(c["candidate"]["non_stop"],1)
        self.assertEqual(c["candidate"]["unknown"],0)
        self.assertEqual(c["visible_stop_delta"],-3)
        self.assertEqual(result["paired_total"]["pairs"],23)  # legacy metric unchanged
        self.assertEqual(c["paired_visible_total"]["pairs"],21)
        self.assertEqual(c["paired_visible_ttft"]["pairs"],21)
        self.assertEqual(sum(v["visible_stop"] for v in c["candidate"]["by_domain"].values()),21)
        self.assertNotIn("synthetic reasoning", json.dumps(result))

    def test_missing_diagnostic_not_assumed_visible(self):
        before, after = fixture()
        c = pinned_compare(before, after)["final_answer_coverage"]
        self.assertEqual(c["baseline"]["unknown"],24)
        self.assertIsNone(c["visible_stop_delta"])
        self.assertEqual(c["paired_visible_total"]["pairs"],0)

    def test_inconsistent_diagnostic_not_assumed_visible(self):
        before, after = fixture()
        for report in (before,after):
            for row in report["rows"]:
                row["diagnostic"]="exact" if row["correct"] else "wrong_integer"
        after["rows"][0]["diagnostic"]="exact"  # contradicts correct=False
        c = pinned_compare(before, after)["final_answer_coverage"]
        self.assertEqual(c["candidate"]["unknown"],1)
        self.assertIsNone(c["visible_stop_delta"])

    def test_resumed_report_has_no_visible_latency(self):
        before,after=fixture()
        for report in (before,after):
            for row in report["rows"]:
                row["diagnostic"]="exact" if row["correct"] else "wrong_integer"
        after.update(sessions=2,timing_comparable=False)
        c=pinned_compare(before,after)["final_answer_coverage"]
        self.assertEqual(c["candidate"]["visible_stop"],24)
        self.assertEqual(c["paired_visible_total"]["pairs"],0)


if __name__ == "__main__":
    unittest.main()
