"""Simulated owner events and independent negative controls."""
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import json
import unittest

from bench_text_receipt import examples, score, trial
from inference_phase import observe
from text_receipt import TextReceipt, classify_text


class TextTests(unittest.TestCase):
    def setUp(self):
        self.payload = examples()["normal"][0]

    def test_paired_status(self):
        self.assertEqual(score()["false_confirmations"], 14)
        self.assertEqual(score(TextReceipt), dict(valid=2, false_confirmations=0,
                                                missed=0, correct_rejections=14))
        for name, (payload, expected) in examples().items():
            with self.subTest(case=name):
                result = trial(payload, TextReceipt)
                self.assertEqual(result[:3], trial(payload)[:3])
                self.assertEqual(result[3]["reply"], expected)
                self.assertEqual(result[3]["confirmed_text"], expected == "text_stop")

    def test_fault_boundaries(self):
        for fault, retained, reply, idle, released in (
            ("timeout", True, "unobserved", "unobserved", False),
            ("cancel", True, "text_stop", "unobserved", False),
            ("busy", True, "text_stop", "no", False),
            ("release", True, "text_stop", "yes", False),
            ("unwind", False, "text_stop", "yes", True),
        ):
            with self.subTest(fault=fault):
                after = trial(self.payload, TextReceipt, fault)
                self.assertEqual(after[:3], trial(self.payload, None, fault)[:3])
                self.assertIs(after[1], retained)
                self.assertEqual(after[3], dict(reply=reply, idle=idle, release_observed=released,
                                               guard_returned=False, invalid_sequence=False,
                                               confirmed_text=False))

    def test_prior_phase_cannot_locate_release(self):
        for fail_after_release in (False, True):
            events = []
            receipt = TextReceipt()
            error = OSError("synthetic detail")

            def guard(root, execute, ready, idle):
                receipt.answered(execute())
                receipt.checked(idle())
                if fail_after_release:
                    receipt.released()
                raise error

            with self.assertRaises(OSError) as exc:
                observe(guard, None, lambda: self.payload, None, lambda: True, sink=events.append)
            self.assertIs(exc.exception, error)
            self.assertEqual(events[0]["phase"], "after_idle")
            record = receipt.finish(False)
            self.assertIs(record["release_observed"], fail_after_release)
            self.assertFalse(record["confirmed_text"])

    def test_sequences(self):
        operations = dict(A=lambda r: r.answered(self.payload), Y=lambda r: r.checked(True),
                          N=lambda r: r.checked(False), R=lambda r: r.released())
        for size in range(6):
            for sequence in product(operations, repeat=size):
                receipt = TextReceipt()
                for op in sequence:
                    operations[op](receipt)
                expected = "".join(sequence) in ("AYR", "ANYR", "ANNYR")
                self.assertIs(receipt.finish(True)["confirmed_text"], expected, sequence)
                self.assertFalse(receipt.finish(True)["confirmed_text"])

    def test_no_truth_conversion(self):
        class Opaque:
            def __bool__(self):
                raise AssertionError
        for value in (1, "true", None, Opaque()):
            receipt = TextReceipt()
            receipt.answered(self.payload)
            receipt.checked(value)
            receipt.released()
            self.assertFalse(receipt.finish(True)["confirmed_text"])
            self.assertEqual(classify_text(dict(self.payload, done=value)), "unknown_done")

    def test_json_controls(self):
        msg = self.payload["message"]
        for bad in (None, [], 0, "data", True):
            self.assertEqual(classify_text(bad), "invalid_payload")
            self.assertEqual(classify_text(dict(self.payload, message=bad)), "invalid_message")
        for bad in (None, 1, [], "  ", "\u2003"):
            record = dict(self.payload, message=dict(msg, content=bad))
            self.assertNotEqual(classify_text(record), "text_stop")
        self.assertEqual(classify_text(dict(self.payload, message=dict(msg, tool_calls=[]))),
                         "text_stop")

    def test_isolation_and_privacy(self):
        inputs = list(examples().values()) * 4
        with ThreadPoolExecutor(max_workers=4) as pool:
            outcomes = pool.map(lambda x: trial(x[0], TextReceipt)[3], inputs)
            for (_, category), row in zip(inputs, outcomes):
                self.assertEqual(row["reply"], category)
                self.assertNotIn("synthetic", json.dumps(row))
                self.assertEqual(set(row), {"reply", "idle", "release_observed",
                                            "guard_returned", "invalid_sequence", "confirmed_text"})

    def test_payload_fault_matrix(self):
        faults = (None, "timeout", "cancel", "busy", "release", "unwind")
        for (payload, label), fault in product(examples().values(), faults):
            baseline = trial(payload, None, fault)
            observed = trial(payload, TextReceipt, fault)
            self.assertEqual(observed[:3], baseline[:3])
            self.assertIs(observed[3]["confirmed_text"], fault is None and label == "text_stop")
