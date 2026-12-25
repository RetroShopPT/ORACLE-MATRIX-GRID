"""Synthetic regressions only: no model evaluation or training data."""
import ast
import copy
import itertools
import unittest

import converter_static_contract as c


def sample_side():
    calls = {x[0]: {"shape_ok": True, "body_sha256": "a", "owner": "Example"} for x in c.CALLS}
    calls["encode_default"]["add_special_tokens_default"] = True
    return {"tokenizer_class": "Example", "config_registered": True, "calls": calls}


def mutation_cases():
    for mask in itertools.product((False, True), repeat=6):
        base = sample_side()
        candidate = copy.deepcopy(base)
        shape, missing, cls, registration, body, default = mask
        if shape:
            candidate["calls"]["decode"]["shape_ok"] = False
        if missing:
            del candidate["calls"]["get_vocab"]
        if cls:
            candidate["tokenizer_class"] = "Different"
        if registration:
            candidate["config_registered"] = False
        if body:
            candidate["calls"]["encode_no_special"]["body_sha256"] = "b"
        if default:
            candidate["calls"]["encode_default"]["add_special_tokens_default"] = False
        yield base, candidate, any(mask)


class ContractTests(unittest.TestCase):
    def test_digest(self):
        blob = b"example\n"
        self.assertEqual(c.checked(blob, c.blob_sha(blob)), blob)
        with self.assertRaisesRegex(ValueError, "source_blob_identity"):
            c.checked(blob+b"x", c.blob_sha(blob))
        with self.assertRaisesRegex(ValueError, "source_size"):
            c.checked(b"x"*(c.MAX_BLOB+1), "x")

    def test_missing_source(self):
        with self.assertRaisesRegex(ValueError, "exact_members"):
            c.qualify({}, {})

    def test_mro_diamond(self):
        classes = c.top_classes(ast.parse("class A:\n def f(self): pass\nclass B(A): pass\nclass C(A):\n def f(self): pass\nclass D(B,C): pass"))
        self.assertEqual(c.mro(classes,"D"), ["D","B","C","A"])
        self.assertEqual(c.member(classes,"D","f")[0],"C")

    def test_opaque_mro(self):
        classes = c.top_classes(ast.parse("class A:\n def f(self): pass\nclass D(Unknown,A): pass"))
        with self.assertRaisesRegex(ValueError,"opaque_base_before_member"):
            c.member(classes,"D","f")

    def test_duplicate_class(self):
        with self.assertRaisesRegex(ValueError,"duplicate_class"):
            c.top_classes(ast.parse("class A: pass\nclass A: pass"))

    def test_missing_member(self):
        with self.assertRaisesRegex(ValueError,"member_missing"):
            c.member(c.top_classes(ast.parse("class A: pass")),"A","absent")

    def test_shapes(self):
        method=ast.parse("def f(self, text, /, *, flag): pass").body[0]
        self.assertTrue(c.shape(method,1,("flag",)))
        self.assertFalse(c.shape(method,1,()))
        self.assertFalse(c.shape(method,0,("text","flag")))
        prop=ast.parse("@property\ndef f(self): pass").body[0]
        self.assertTrue(c.shape(prop,0,(),True))
        self.assertFalse(c.shape(prop,0,()))
        self.assertFalse(c.shape(method,0,(),True))

    def test_default_and_body_fingerprint(self):
        a,b,d = [ast.parse(x).body[0] for x in (
            'def f(self, add_special_tokens=True):\n "old docs"\n return 1',
            'def f(self, add_special_tokens=False):\n "new docs"\n return 1',
            'def f(self, add_special_tokens=True): return 2')]
        self.assertIs(c.literal_default(a,"add_special_tokens"),True)
        self.assertIs(c.literal_default(b,"add_special_tokens"),False)
        self.assertEqual(c.method_fingerprint(a),c.method_fingerprint(b))
        self.assertNotEqual(c.method_fingerprint(a),c.method_fingerprint(d))

    def test_literal_mapping(self):
        rows=c.mapping_rows(c.assign(ast.parse("M=OrderedDict([('qwen2', ('A','B'))])"),"M"))
        self.assertIn("qwen2",rows)
        with self.assertRaisesRegex(ValueError,"mapping_duplicate"):
            c.mapping_rows(c.assign(ast.parse("M=[('q','A'),('q','B')]"),"M"))
        with self.assertRaisesRegex(ValueError,"unknown_availability_condition"):
            c.branch_name(ast.parse("'A' if arbitrary() else None",mode="eval").body)

    def test_route_anchor(self):
        with self.assertRaisesRegex(ValueError,"resolver_branch_unqualified"):
            c.anchors(ast.parse("x = 1"),("x = 2",))

    def test_mutation_matrix(self):
        total=correct_base=correct_new=false_accept_base=0
        for base,candidate,expected in mutation_cases():
            with self.subTest(candidate=candidate):
                result=c.compare(base,candidate)
                total+=1
                correct_base+=int((not c.naive_available(base,candidate))==expected)
                correct_new+=int(result["requires_runtime_review"]==expected)
                false_accept_base+=int(expected and result["naive_available"])
                self.assertEqual(result["requires_runtime_review"],expected)
                self.assertFalse(result["static_equivalence_claim_allowed"])
        self.assertEqual((total,correct_base,correct_new,false_accept_base),(64,33,64,31))


if __name__=="__main__":
    unittest.main()
