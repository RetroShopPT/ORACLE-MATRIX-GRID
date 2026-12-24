import unittest
from check_official_vision import evaluate, REFERENCE_BOX


def fixture():
    return {"answers": {
        "position": {"type": "choice", "choice": "left", "confidence": .8,
                     "probabilities": {"left": .9, "middle": .05, "right": .05}},
        "parcel": {"type": "bbox", "confidence": .9, "coordinate_format": "normalized_xyxy",
                   "bbox": dict(zip(("x1", "y1", "x2", "y2"), REFERENCE_BOX))}},
        "usage": {"input_tokens": 1287}}


class VisionCheckerTests(unittest.TestCase):
    def test_exact_box(self):
        result = evaluate(fixture())
        self.assertTrue(result["passed"])
        self.assertAlmostEqual(result["iou"], 1)

    def test_wrong_choice(self):
        x = fixture()
        x["answers"]["position"].update(choice="right", probabilities={"left": .05, "middle": .05, "right": .9})
        result = evaluate(x)
        self.assertTrue(result["schema_valid"])
        self.assertFalse(result["passed"])

    def test_wrong_box(self):
        x = fixture()
        x["answers"]["parcel"]["bbox"] = {"x1": .5, "y1": .5, "x2": .8, "y2": .8}
        self.assertFalse(evaluate(x)["passed"])

    def test_malformed_and_non_finite(self):
        for v in (None, float("nan"), True, -0.1, 1.1):
            with self.subTest(v=v):
                x = fixture()
                x["answers"]["position"]["confidence"] = v
                self.assertFalse(evaluate(x)["schema_valid"])
        self.assertFalse(evaluate({})["passed"])

    def test_non_normalized_and_wrong_argmax(self):
        x = fixture()
        x["answers"]["position"]["probabilities"]["left"] = .1
        self.assertFalse(evaluate(x)["schema_valid"])
        x = fixture()
        x["answers"]["position"]["choice"] = "right"
        self.assertFalse(evaluate(x)["schema_valid"])

    def test_empty_tokens_and_inverted_box(self):
        x = fixture()
        x["usage"]["input_tokens"] = 0
        self.assertFalse(evaluate(x)["passed"])
        x = fixture()
        x["answers"]["parcel"]["bbox"]["x1"] = .9
        self.assertFalse(evaluate(x)["passed"])


if __name__ == "__main__":
    unittest.main()
