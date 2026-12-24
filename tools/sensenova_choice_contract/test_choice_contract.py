import copy
import json
import unittest
from choice_contract import (MAX_RESPONSE_BYTES, validate_choice,
                             candidate_for_simulation)

QUESTION = "colour"
OPTIONS = ("green", "red", "blue")

def response(p=(.8,.1,.1), chosen="green"):
    top = max(p)
    c = max(0., (top-1/len(p))/(1-1/len(p)))
    return {"model":"SenseNova-Decision", "answers":{QUESTION:{
        "type":"choice", "choice":chosen, "probabilities":dict(zip(OPTIONS,p)),
        "confidence":c}}, "usage":{"input_tokens":23,"output_tokens":0}}

def encode(item):
    return json.dumps(item, separators=(",",":")).encode()

def fixtures():
    base=response()
    good=[("valid",base),("valid_but_wrong_for_green_target",response((.1,.8,.1),"red")),
          ("valid_tie",response((.45,.45,.1))),
          ("valid_uniform",response((1/3,1/3,1/3))),
          ("valid_certain",response((1,0,0))),
          ("valid_weak",response((.36,.34,.30))),
          ("valid_boundary",response((.6,.25,.15)))]
    for name,obj in good:
        yield name,encode(obj),True
    def changed(edit):
        obj=copy.deepcopy(base);edit(obj,obj["answers"][QUESTION]);return encode(obj)
    bad=[
        ("forged_confidence",lambda r,a:a.update(confidence=1.0)),
        ("underreported_confidence",lambda r,a:a.update(confidence=0.1)),
        ("bool_confidence",lambda r,a:a.update(confidence=True)),
        ("bool_probability",lambda r,a:a.update(probabilities={"green":True,"red":0,"blue":0})),
        ("bad_sum",lambda r,a:a["probabilities"].update(red=.2)),
        ("negative_probability",lambda r,a:a["probabilities"].update(red=-.1)),
        ("wrong_argmax",lambda r,a:a.update(choice="red")),
        ("unknown_choice",lambda r,a:a.update(choice="shell")),
        ("unknown_option",lambda r,a:a["probabilities"].update(shell=0)),
        ("extra_answer_field",lambda r,a:a.update(command="anything")),
        ("wrong_model",lambda r,a:r.update(model="other")),
        ("extra_envelope",lambda r,a:r.update(action="anything")),
        ("bool_input_tokens",lambda r,a:r["usage"].update(input_tokens=True)),
        ("invalid_output_tokens",lambda r,a:r["usage"].update(output_tokens=-1)),
        ("missing_confidence",lambda r,a:a.pop("confidence")),
        ("extra_question",lambda r,a:r["answers"].update(extra=a.copy())),
        ("nan_confidence",lambda r,a:a.update(confidence=float("nan"))),
        ("infinite_probability",lambda r,a:a["probabilities"].update(red=float("inf"))),
        ("large_integer",lambda r,a:a.update(confidence=10**1000)),
        ("wrong_type",lambda r,a:a.update(type="score")),
        ("empty_probability_map",lambda r,a:a.update(probabilities={})),
    ]
    for name,edit in bad:
        yield name,changed(edit),False
    valid=encode(base)
    yield "duplicate_confidence",valid.replace(b'"confidence":',b'"confidence":0.0,"confidence":',1),False
    yield "duplicate_choice",valid.replace(b'"choice":',b'"choice":"shell","choice":',1),False
    yield "duplicate_probability",valid.replace(b'"green":',b'"green":0.0,"green":',1),False
    yield "duplicate_model",valid.replace(b'"model":',b'"model":"other","model":',1),False
    yield "trailing_json",valid+b" {}",False
    yield "utf16_envelope",valid.decode().encode("utf-16"),False
    yield "oversized",valid+b" "*(MAX_RESPONSE_BYTES+1),False
    yield "deep_nesting",b"["*1400+b"]"*1400,False
    yield "invalid_utf8",b"\xff",False

class ChoiceContractTests(unittest.TestCase):
    def test_frozen_fixtures(self):
        for name,raw,expected in fixtures():
            with self.subTest(name=name):
                self.assertEqual(validate_choice(raw,QUESTION,OPTIONS).valid,expected)

    def test_abstention_and_wrong_answer_separation(self):
        def simulate(obj):
            return candidate_for_simulation(validate_choice(encode(obj),QUESTION,OPTIONS),
                                            confidence_floor=.2,margin_floor=.05)
        self.assertEqual(simulate(response()),"green")
        self.assertIsNone(simulate(response((.45,.45,.1))))
        self.assertIsNone(simulate(response((.36,.34,.3))))
        self.assertEqual(simulate(response((.1,.8,.1),"red")),"red")
        # Valid and confidently wrong is possible. Only the holdout scores truth.
        self.assertNotEqual(simulate(response((.1,.8,.1),"red")),"green")

    def test_single_option_is_out_of_scope(self):
        with self.assertRaises(ValueError):
            validate_choice(encode(response()),QUESTION,("green",))

    def test_bad_trusted_contract(self):
        for options in [("green","green"),("green","shell command"),["green","red"]]:
            with self.subTest(options=options),self.assertRaises(ValueError):
                validate_choice(encode(response()),QUESTION,options)

    def test_bad_experiment_floors(self):
        evidence=validate_choice(encode(response()),QUESTION,OPTIONS)
        for floor in [-1,2,True,float("nan")]:
            with self.subTest(floor=floor),self.assertRaises(ValueError):
                candidate_for_simulation(evidence,confidence_floor=floor,margin_floor=.1)

    def test_probabilities_are_not_confidence(self):
        obj=response((.6,.25,.15))
        self.assertAlmostEqual(obj["answers"][QUESTION]["confidence"],.4)
        obj["answers"][QUESTION]["confidence"]=.6
        self.assertFalse(validate_choice(encode(obj),QUESTION,OPTIONS).valid)

    def test_no_candidate_for_invalid(self):
        evidence=validate_choice(b"{}",QUESTION,OPTIONS)
        self.assertIsNone(candidate_for_simulation(evidence,confidence_floor=0,margin_floor=0))

if __name__=="__main__":
    unittest.main()
