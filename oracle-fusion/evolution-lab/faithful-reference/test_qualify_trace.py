import unittest
from qualify_trace import MOVE, qualify

CLEAR = "T=0 unique=512 moira_first_boundary=512 moira=512 musashi=512 agreement=512"
TRACED = CLEAR.replace("T=0", "T=1")
NEGATIVE = TRACED.replace("musashi=512 agreement=512", "musashi=0 agreement=0")
OFF = CLEAR + "\n" + NEGATIVE
ON = CLEAR + "\n" + TRACED

class QualificationTests(unittest.TestCase):
    def check(self, off=OFF, on=ON, move_off=MOVE, move_on=MOVE):
        return qualify(off, on, move_off, move_on)

    def test_exact_paired_result(self):
        r = self.check()
        self.assertEqual((r["baseline_musashi"], r["candidate_musashi"]), (512, 1024))
        self.assertFalse(r["model_weight_gain_verified"])
        self.assertFalse(r["runtime_changed"])

    def test_missing_group(self):
        with self.assertRaises(ValueError):
            self.check(on=CLEAR)

    def test_duplicate_group(self):
        with self.assertRaises(ValueError):
            self.check(on=ON + "\n" + TRACED)

    def test_swapped_modes(self):
        with self.assertRaises(ValueError):
            self.check(off=ON, on=OFF)

    def test_negative_control_must_fail(self):
        with self.assertRaises(ValueError):
            self.check(off=ON)

    def test_one_trace_mismatch(self):
        with self.assertRaises(ValueError):
            self.check(on=ON.replace("agreement=512", "agreement=511", 1))

    def test_moira_wrong_boundary(self):
        with self.assertRaises(ValueError):
            self.check(on=ON.replace("moira_first_boundary=512", "moira_first_boundary=511"))

    def test_incomplete_move_regression(self):
        with self.assertRaises(ValueError):
            self.check(move_on="unique=8192 moira=8191 musashi=8192")

    def test_malformed_row(self):
        with self.assertRaises(ValueError):
            self.check(on=ON.replace("unique=512", "unique=?"))

    def test_repeat_is_not_new_cases(self):
        r = self.check()
        self.assertEqual(r["unique_trace_cases"], 1024)
        self.assertEqual(r["repeated_move_cases"], 8192)

if __name__ == "__main__":
    unittest.main()
