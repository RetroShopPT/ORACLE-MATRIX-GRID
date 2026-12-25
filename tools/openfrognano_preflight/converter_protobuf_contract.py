"""Source-only protobuf gencode gate, not a package/runtime clearance.

The SentencePiece path is conditional; proving its version gate cannot prove
that the Qwen BPE happy path uses it, or that conversion succeeds.
No third-party source is executed. No bypass flag is permitted.
"""
import ast
import hashlib
import itertools
import json
from pathlib import Path
from time import perf_counter

PINS = {'new_backend': ['huggingface/transformers',
                 '7c10499824af65dad91c0f7e0122ab6282d5994c',
                 'src/transformers/tokenization_utils_tokenizers.py',
                 'fc2b02f78309baffbc9588bef333d0b50676fbfc'],
 'new_base': ['huggingface/transformers',
              '7c10499824af65dad91c0f7e0122ab6282d5994c',
              'src/transformers/tokenization_utils_base.py',
              'f8f203643cf0881bf709cc6e6a39dde575e535ed'],
 'new_generated': ['huggingface/transformers',
                   '7c10499824af65dad91c0f7e0122ab6282d5994c',
                   'src/transformers/utils/sentencepiece_model_pb2_new.py',
                   '2ea4f4d64ce660b3d59d60c0650f5849e4fd2251'],
 'new_import': ['huggingface/transformers',
                '7c10499824af65dad91c0f7e0122ab6282d5994c',
                'src/transformers/utils/import_utils.py',
                'e490dc2b1685ad5d95f239fd437ceb1ceabefa5f'],
 'new_message': ['protocolbuffers/protobuf',
                 'cd9ea386b0feb3983d4e9ea59bd5c07bd36f8183',
                 'python/google/protobuf/message.py',
                 'bfab0f98062590f3dc23630d06a2022ba42759a3'],
 'new_runtime': ['protocolbuffers/protobuf',
                 'cd9ea386b0feb3983d4e9ea59bd5c07bd36f8183',
                 'python/google/protobuf/runtime_version.py',
                 '5c52bc01e55e7f3441e5d4c9330e28a42e6ff1ad'],
 'new_slow': ['huggingface/transformers',
              '7c10499824af65dad91c0f7e0122ab6282d5994c',
              'src/transformers/convert_slow_tokenizer.py',
              'ecee80d68680c59cd95cd86b8bc42d342d0b3b22'],
 'old_backend': ['huggingface/transformers',
                 '753d61104116eefc8ffc977327b441ee0c8d599f',
                 'src/transformers/tokenization_utils_fast.py',
                 'fe4873d61b378410c90db80b4b19094f3c6ab292'],
 'old_base': ['huggingface/transformers',
              '753d61104116eefc8ffc977327b441ee0c8d599f',
              'src/transformers/tokenization_utils_base.py',
              '2dbbe296aa22c87e7dc4c13d1e1ccd4de390c6f0'],
 'old_generated': ['huggingface/transformers',
                   '753d61104116eefc8ffc977327b441ee0c8d599f',
                   'src/transformers/utils/sentencepiece_model_pb2_new.py',
                   '2ea4f4d64ce660b3d59d60c0650f5849e4fd2251'],
 'old_import': ['huggingface/transformers',
                '753d61104116eefc8ffc977327b441ee0c8d599f',
                'src/transformers/utils/import_utils.py',
                '2bf0464dbf42d134a5b404e527c94364f62eca80'],
 'old_message': ['protocolbuffers/protobuf',
                 '081fbf471d9ee13a1d95c652796655e62d599c07',
                 'python/google/protobuf/message.py',
                 '29ebd7b0e2e7cdc994ae529eb06c636b336e27f5'],
 'old_slow': ['huggingface/transformers',
              '753d61104116eefc8ffc977327b441ee0c8d599f',
              'src/transformers/convert_slow_tokenizer.py',
              'd8588b9e13ddafeba6c33af9582eb9a955cd6cd9'],
 'sp_generated': ['google/sentencepiece',
                  'v0.2.3',
                  'python/src/sentencepiece/sentencepiece_model_pb2.py',
                  '47e7d0597c96d9bfb9676a4eca2c0277118b3d6b']}

OLD_RUNTIME_MISSING_AT = "081fbf471d9ee13a1d95c652796655e62d599c07"
# GitHub contents API returned 404 for this exact path/revision.
OLD_RUNTIME_PATH = "python/google/protobuf/runtime_version.py"
GEN_REQUIRED = (7, 36, 1)
CANDIDATE_VERSION = (7, 37, 1)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def parse_pinned(root):
    trees, sizes = {}, {}
    for name, (_, _, _, expected) in PINS.items():
        path = Path(root) / (name + ".py")
        raw = path.read_bytes()
        require(len(raw) <= 512 * 1024, "source_size")
        digest = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
        require(digest == expected, "source_identity:" + name)
        trees[name] = ast.parse(raw)
        sizes[name] = len(raw)
    return trees, sizes


def named(parent, name, kind=ast.FunctionDef):
    matches = [n for n in parent.body if isinstance(n, kind) and n.name == name]
    require(len(matches) == 1, "declaration:" + name)
    return matches[0]


def shape(node):
    return ast.dump(node, include_attributes=False)


def expression(text):
    return ast.parse(text, mode="eval").body


def imports(parent, module, name):
    return any(isinstance(n, ast.ImportFrom) and n.module == module
               and any(a.name == name for a in n.names) for n in ast.walk(parent))


def generated_requirement(tree):
    """Extract the exact top-level generated version declaration or abstain."""
    calls = [node.value for node in tree.body
             if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)
             and ast.unparse(node.value.func) == "_runtime_version.ValidateProtobufRuntimeVersion"]
    has_import = imports(tree, "google.protobuf", "runtime_version")
    if not has_import and not calls:
        return None  # absence is not compatibility evidence
    require(has_import and len(calls) == 1, "generated_contract_ambiguous")
    call = calls[0]
    require(len(call.args) == 6 and not call.keywords, "generated_signature")
    require(ast.unparse(call.args[0]) == "_runtime_version.Domain.PUBLIC", "generated_domain")
    v = tuple(ast.literal_eval(x) for x in call.args[1:4])
    require(all(type(x) is int and x >= 0 for x in v), "generated_version")
    require(ast.literal_eval(call.args[4]) == "" and
            ast.literal_eval(call.args[5]) == "sentencepiece_model.proto", "generated_scope")
    return v


def validate_sources(root):
    trees, sizes = parse_pinned(root)
    a, b = [named(trees[n], "import_protobuf") for n in ("old_slow", "new_slow")]
    require(shape(a) == shape(b), "helper_drift")
    first = a.body[0]
    require(isinstance(first, ast.If) and ast.unparse(first.test) == "is_sentencepiece_available()"
            and imports(first, "sentencepiece", "sentencepiece_model_pb2"), "sentencepiece_priority")
    require(isinstance(first.body[-1], ast.Return), "sentencepiece_no_fallback")
    require(imports(a, "transformers.utils", "sentencepiece_model_pb2_new"), "fallback_missing")
    sp = generated_requirement(trees["sp_generated"])
    require(sp == GEN_REQUIRED, "generation_pin")
    require(generated_requirement(trees["old_generated"]) is None and
            generated_requirement(trees["new_generated"]) is None, "fallback_contract")
    require(shape(trees["old_generated"]) == shape(trees["new_generated"]), "fallback_drift")
    classes = [named(trees[n], "DecodeError", ast.ClassDef) for n in ("old_message", "new_message")]
    require(shape(classes[0]) == shape(classes[1]), "DecodeError_drift")
    for n in ("old_message", "new_message"):
        require(ast.unparse(named(trees[n], "Error", ast.ClassDef).bases[0]) == "Exception", "error_base")
    old, new = [named(trees[n], "import_protobuf_decode_error") for n in ("old_base", "new_base")]
    require(imports(old, "google.protobuf.message", "DecodeError") and
            imports(new, "google.protobuf.message", "DecodeError"), "decode_error_import")
    require(isinstance(old.body[0].orelse[0], ast.Raise) and
            isinstance(new.body[-1], ast.Return) and ast.literal_eval(new.body[-1].value) == (),
            "error_handler_contract")
    for n in ("old_import", "new_import"):
        available = named(trees[n], "is_protobuf_available")
        require(any(isinstance(x, ast.Constant) and x.value == "google.protobuf"
                    for x in ast.walk(available)), "availability_probe")
    # Imports of conversion helpers are eager; their actual generated-schema
    # calls are conditional. The full import graph is not established here.
    require(imports(trees["old_backend"], "convert_slow_tokenizer", "convert_slow_tokenizer")
            and imports(trees["new_backend"], "convert_slow_tokenizer", "SpmConverter"), "backend_route")
    # Verify both tokenization base files actually use that lazy exception type.
    for n in ("old_base", "new_base"):
        require(any(isinstance(x, ast.ExceptHandler) and x.type is not None
                    and ast.unparse(x.type) == "import_protobuf_decode_error()"
                    for x in ast.walk(trees[n])), "decode_handler_missing")
    old_sp = named(named(trees["old_slow"], "SentencePieceExtractor", ast.ClassDef), "__init__")
    new_sp = named(named(trees["new_slow"], "SentencePieceExtractor", ast.ClassDef), "__init__")
    require(imports(old_sp, "sentencepiece", "SentencePieceProcessor"), "old_extractor")
    require(any(isinstance(x, ast.Call) and ast.unparse(x.func) == "import_protobuf"
                for x in ast.walk(new_sp)), "new_extractor")
    r = trees["new_runtime"]
    constants = {x.targets[0].id: ast.literal_eval(x.value)
                 for x in r.body if isinstance(x, ast.Assign) and len(x.targets) == 1
                 and isinstance(x.targets[0], ast.Name)
                 and x.targets[0].id in {"OSS_MAJOR", "OSS_MINOR", "OSS_PATCH", "OSS_SUFFIX"}}
    require(tuple(constants["OSS_" + k] for k in ("MAJOR", "MINOR", "PATCH")) == CANDIDATE_VERSION
            and constants["OSS_SUFFIX"] == "", "runtime_version")
    blocks = [x for x in named(r, "ValidateProtobufRuntimeVersion").body if isinstance(x, ast.If)]
    checks = [x.test for x in blocks]
    expected = [
        "disable_flag is not None and disable_flag.lower() == 'true'",
        "gen_major < 0 or gen_minor < 0 or gen_patch < 0",
        "gen_domain != DOMAIN",
        "MAJOR < gen_major or (MAJOR == gen_major and MINOR < gen_minor) or "
        "(MAJOR == gen_major and MINOR == gen_minor and PATCH < gen_patch)",
    ]
    require([shape(x) for x in checks] == [shape(expression(x)) for x in expected], "runtime_policy_drift")
    require(isinstance(blocks[0].body[0], ast.Return) and isinstance(blocks[1].body[0], ast.Raise)
            and all(isinstance(x.body[0], ast.Expr) and isinstance(x.body[0].value, ast.Call)
                    and ast.unparse(x.body[0].value.func) == "_ReportVersionError"
                    for x in blocks[2:]), "runtime_rejection_drift")
    require(isinstance(named(r, "_ReportVersionError").body[0], ast.Raise), "runtime_error_drift")
    # Report static facts separately from runtime success. The fallback's
    # lack of a declaration is not treated as an allowed gate.
    return {"source_pins": PINS, "source_files": len(PINS), "source_bytes": sum(sizes.values()),
            "sentencepiece_generated_version": list(sp),
            "old_runtime_module_lookup": "404 at pinned source revision (not wheel inspection)",
            "old_runtime_revision": OLD_RUNTIME_MISSING_AT,
            "old_runtime_path": OLD_RUNTIME_PATH,
            "new_runtime_version": list(CANDIDATE_VERSION),
            "sentencepiece_priority_same": True, "fallback_blob_same_unversioned": True,
            "decode_error_class_same": True, "missing_protobuf_handler_changed": True,
            "sentencepiece_extractor_changed": True,
            "reference_conditional_version_gate": "blocked_missing_runtime_version_source",
            "candidate_conditional_version_gate": "static_version_check_passes",
            "bpe_reachability_proven": False, "runtime_import_verified": False,
            "conversion_verified": False, "clearance": False}


def classify(version, *, package_present, decode_error, validator_present, domain, bypass):
    """Conservative synthetic preflight for the *versioned* selected schema.

    Models the reviewed non-bypassed public validator only. A positive means
    the version floor is satisfied, never whole-package compatibility.
    """
    if any(type(x) is not bool for x in (package_present, decode_error, validator_present, bypass)):
        return "invalid_metadata"
    if (type(version) is not tuple or len(version) != 3 or
            any(type(x) is not int or x < 0 for x in version)
            or domain not in ("PUBLIC", "GOOGLE_INTERNAL")):
        return "invalid_metadata"
    if bypass:
        return "bypass_forbidden"
    if not package_present or not decode_error:
        return "missing_dependency"
    if not validator_present:
        return "missing_validator"
    if domain != "PUBLIC":
        return "domain_mismatch"
    if version < GEN_REQUIRED:
        return "older_runtime"
    return "static_version_check_passes"


def baseline(version, *, package_present, decode_error, validator_present, domain, bypass):
    # Simplified availability-only reference (not a claim about production).
    return package_present and decode_error


def matrix():
    versions = [(4,25,9), (7,35,99), (7,36,0), (7,36,1),
                (7,36,2), (7,37,1), (8,0,0)]
    accepted_versions = {(7,36,1), (7,36,2), (7,37,1), (8,0,0)}
    result = dict(cases=0, expected_static_pass=0, baseline_correct=0,
                  candidate_correct=0, baseline_false_accept=0, candidate_false_accept=0)
    counts = {}
    t = perf_counter()
    for v, p, e, present, domain, bypass in itertools.product(
            versions, (False, True), (False, True), (False, True),
            ("PUBLIC", "GOOGLE_INTERNAL"), (False, True)):
        kw = dict(package_present=p, decode_error=e, validator_present=present,
                  domain=domain, bypass=bypass)
        reference = v in accepted_versions and (p,e,present,domain,bypass) == (True,True,True,"PUBLIC",False)
        b = baseline(v, **kw)
        status = classify(v, **kw)
        c = status == "static_version_check_passes"
        counts[status] = counts.get(status, 0) + 1
        result["cases"] += 1
        result["expected_static_pass"] += reference
        result["baseline_correct"] += b == reference
        result["candidate_correct"] += c == reference
        result["baseline_false_accept"] += b and not reference
        result["candidate_false_accept"] += c and not reference
    result.update(status_counts=counts, elapsed_seconds=perf_counter()-t,
                  runtime_executed=False, model_evaluated=False)
    return result


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--sources", type=Path)
    args = parser.parse_args()
    result = {"synthetic": matrix()}
    if args.sources is not None:
        start = perf_counter()
        result["source"] = validate_sources(args.sources)
        result["source_seconds"] = perf_counter() - start
    print(json.dumps(result, sort_keys=True))
