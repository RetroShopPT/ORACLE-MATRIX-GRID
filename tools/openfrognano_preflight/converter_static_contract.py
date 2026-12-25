"""Static, pinned tokenizer/config path witness for the OpenFrogNano text converter.

No third-party source is imported or executed; no package/model is installed.
This is deliberately a path-specific review, not a proof of runtime equivalence.
"""
from __future__ import annotations

import ast
import hashlib
import inspect
import json
import time
import urllib.request
from urllib.parse import urlparse

LLAMA = "ggml-org/llama.cpp"
LLAMA_REV = "7b923e60af99239b876f33c192b736623ab573cf"
TF = "huggingface/transformers"
OLD = "753d61104116eefc8ffc977327b441ee0c8d599f"
NEW = "7c10499824af65dad91c0f7e0122ab6282d5994c"
MODEL_REV = "6d2660ad59487fbbef8dcf4d04ddcfb427e0f2af"
PREFIX = "src/transformers/"
# Exact public Git blobs observed at the pinned revisions. No source body is published.
SOURCES = {
    "llama_base": (LLAMA, LLAMA_REV, "conversion/base.py", "fd644cb37cdfffffba74c431cd554170bbc2daa7"),
    "llama_qwen": (LLAMA, LLAMA_REV, "conversion/qwen.py", "c48f43a367678cb990e460678498001c69e2418c"),
    "old_auto": (TF, OLD, PREFIX+"models/auto/tokenization_auto.py", "163aba1cb12753ec7f9e487347b2a604df35fb28"),
    "old_config_auto": (TF, OLD, PREFIX+"models/auto/configuration_auto.py", "f6a12e7cef986fb837abbfee0cc81b64b7148b50"),
    "old_config_base": (TF, OLD, PREFIX+"configuration_utils.py", "126b683e672dfd2cafceaf4cd7054a324f313d52"),
    "old_tokenizer": (TF, OLD, PREFIX+"models/qwen2/tokenization_qwen2_fast.py", "dda8123c7d6b255e94c906024e644439ef3f2aea"),
    "old_backend": (TF, OLD, PREFIX+"tokenization_utils_fast.py", "fe4873d61b378410c90db80b4b19094f3c6ab292"),
    "old_base": (TF, OLD, PREFIX+"tokenization_utils_base.py", "2dbbe296aa22c87e7dc4c13d1e1ccd4de390c6f0"),
    "new_auto": (TF, NEW, PREFIX+"models/auto/tokenization_auto.py", "1041b941fc3ad96aaa1802acab4f2178a60a7337"),
    "new_config_auto": (TF, NEW, PREFIX+"models/auto/configuration_auto.py", "328c5d789a780cf977c296d5d643fa8116649a27"),
    "new_config_mapping": (TF, NEW, PREFIX+"models/auto/auto_mappings.py", "c7d95a1ad4bd8e430fcc527af484888a595b9244"),
    "new_config_base": (TF, NEW, PREFIX+"configuration_utils.py", "30b0c47b031aa81acbdd7aa46ac297aad7d11efd"),
    "new_config": (TF, NEW, PREFIX+"models/qwen3_5/configuration_qwen3_5.py", "5bf4951a7d59e475dc68897ccba7fc2881491129"),
    "new_tokenizer": (TF, NEW, PREFIX+"models/qwen3_5/tokenization_qwen3_5.py", "28049a4deb4c5fa42f00bc2e5c4a56ca2a689aef"),
    "new_backend": (TF, NEW, PREFIX+"tokenization_utils_tokenizers.py", "fc2b02f78309baffbc9588bef333d0b50676fbfc"),
    "new_base": (TF, NEW, PREFIX+"tokenization_utils_base.py", "f8f203643cf0881bf709cc6e6a39dde575e535ed"),
}
META = {
    "config.json": "02fc3eac773194d1c84debd73c90e5245f27e462",
    "tokenizer_config.json": "eda48d3e75a8e59a8479ee4ec8b37f76e711d9c1",
}
MAX_BLOB = 512 * 1024
MAX_TOTAL = 2 * 1024 * 1024


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def blob_sha(raw):
    return hashlib.sha1(f"blob {len(raw)}\0".encode("ascii") + raw).hexdigest()


def checked(raw, expected):
    require(type(raw) is bytes and len(raw) <= MAX_BLOB, "source_size")
    require(blob_sha(raw) == expected, "source_blob_identity")
    return raw


def fetch(url, limit):
    require(urlparse(url).hostname in {"raw.githubusercontent.com", "huggingface.co"}, "source_host")
    req = urllib.request.Request(url, headers={"User-Agent": "MatrixGrid-static-contract"})
    with urllib.request.urlopen(req, timeout=12) as res:
        require(urlparse(res.geturl()).hostname in {"raw.githubusercontent.com", "huggingface.co"}, "redirect_host")
        raw = res.read(limit+1)
    require(len(raw) <= limit, "source_size")
    return raw


def collect(reader=fetch):
    src, meta = {}, {}
    total = 0
    for name, (repo, rev, path, pin) in SOURCES.items():
        raw = checked(reader(f"https://raw.githubusercontent.com/{repo}/{rev}/{path}", MAX_BLOB), pin)
        total += len(raw)
        require(total <= MAX_TOTAL, "total_bytes")
        src[name] = raw
    for name, pin in META.items():
        raw = checked(reader(f"https://huggingface.co/Tiiny/OpenFrogNano-4B/resolve/{MODEL_REV}/{name}", 100000), pin)
        total += len(raw)
        require(total <= MAX_TOTAL, "total_bytes")
        meta[name] = raw
    return src, meta, total


def tree(raw):
    return ast.parse(raw)


def top_classes(*trees):
    out = {}
    for t in trees:
        for x in t.body:
            if isinstance(x, ast.ClassDef):
                require(x.name not in out, "duplicate_class")
                out[x.name] = x
    return out


def base_names(node):
    require(all(isinstance(x, ast.Name) for x in node.bases), "unsupported_class_base")
    return [x.id for x in node.bases]


def mro(classes, name, trail=()):
    """C3 over supplied source declarations; unknown bases are opaque leaves."""
    require(name not in trail, "class_cycle")
    if name not in classes:
        return [name]
    parents = base_names(classes[name])
    sequences = [mro(classes, p, (*trail, name)) for p in parents] + [parents[:]]
    out = [name]
    while any(sequences):
        sequences = [x for x in sequences if x]
        head = next((x[0] for x in sequences if all(x[0] not in y[1:] for y in sequences)), None)
        require(head is not None, "inconsistent_mro")
        out.append(head)
        for x in sequences:
            if x[0] == head:
                x.pop(0)
    return out


def member(classes, cls, name):
    """Stop at unknown bases: an unseen earlier class could override the member."""
    for owner in mro(classes, cls):
        require(owner in classes, "opaque_base_before_member")
        found = [x for x in classes[owner].body if isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef)) and x.name == name]
        require(len(found) <= 1, "overloaded_or_duplicate_member")
        if found:
            return owner, found[0]
    raise ValueError("member_missing")


def shape(fn, positional, keywords, property_required=False):
    """Static Python binding only. Does not call the function."""
    if not isinstance(fn, ast.FunctionDef):
        return False
    is_property = any(isinstance(x, ast.Name) and x.id == "property" for x in fn.decorator_list)
    if property_required:
        return is_property
    if is_property:
        return False
    a = fn.args
    p = a.posonlyargs + a.args
    default_start = len(p) - len(a.defaults)
    params = []
    for i, arg in enumerate(p):
        default = inspect.Parameter.empty if i < default_start else None
        kind = inspect.Parameter.POSITIONAL_ONLY if i < len(a.posonlyargs) else inspect.Parameter.POSITIONAL_OR_KEYWORD
        params.append(inspect.Parameter(arg.arg, kind, default=default))
    if a.vararg:
        params.append(inspect.Parameter(a.vararg.arg, inspect.Parameter.VAR_POSITIONAL))
    for arg, d in zip(a.kwonlyargs, a.kw_defaults):
        params.append(inspect.Parameter(arg.arg, inspect.Parameter.KEYWORD_ONLY,
                                        default=inspect.Parameter.empty if d is None else None))
    if a.kwarg:
        params.append(inspect.Parameter(a.kwarg.arg, inspect.Parameter.VAR_KEYWORD))
    try:
        # All checked functions are bound instance/class methods.
        if not params or params[0].name not in {"self", "cls"}:
            return False
        inspect.Signature(params).bind(None, *([None]*positional), **{k: None for k in keywords})
        return True
    except (ValueError, TypeError):
        return False


def literal_default(fn, arg):
    pos = fn.args.posonlyargs + fn.args.args
    for p, d in zip(pos[len(pos)-len(fn.args.defaults):], fn.args.defaults):
        if p.arg == arg:
            try: return ast.literal_eval(d)
            except (ValueError, TypeError): return None
    return None


def assign(t, name):
    matches=[]
    for n in t.body:
        if isinstance(n, ast.Assign) and any(isinstance(x, ast.Name) and x.id==name for x in n.targets):
            matches.append(n.value)
        elif isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name) and n.target.id==name:
            matches.append(n.value)
    require(len(matches)==1, "assignment_not_unique:"+name)
    return matches[0]


def mapping_rows(node):
    """Read literal keyed rows, retaining branches as AST (no evaluation)."""
    if isinstance(node, ast.Call) and node.args:
        node=node.args[0]
    require(isinstance(node, (ast.List, ast.Tuple)), "mapping_shape")
    rows={}
    for x in node.elts:
        require(isinstance(x, ast.Tuple) and len(x.elts)==2 and isinstance(x.elts[0],ast.Constant), "mapping_row")
        k=x.elts[0].value
        require(isinstance(k,str) and k not in rows,"mapping_duplicate")
        rows[k]=x.elts[1]
    return rows


def branch_name(n):
    if isinstance(n, ast.IfExp):
        require(ast.unparse(n.test)=="is_tokenizers_available()", "unknown_availability_condition")
        n=n.body
    require(isinstance(n,ast.Constant) and isinstance(n.value,str), "class_mapping_value")
    return n.value


def hp_summary(meta):
    config=json.loads(meta["config.json"]); tok=json.loads(meta["tokenizer_config.json"])
    require(config.get("architectures")==["Qwen3_5ForConditionalGeneration"] and config.get("model_type")=="qwen3_5",
            "model_architecture")
    require(tok.get("tokenizer_class")=="Qwen2Tokenizer" and not any("auto_map" in x for x in (config,tok,config["text_config"])),
            "unexpected_tokenizer_or_dynamic_mapping")
    return {"architecture":config["architectures"][0],"model_type":config["model_type"],
            "declared_tokenizer":tok["tokenizer_class"],"vocab_size":config["text_config"]["vocab_size"],
            "auto_map":False}


def method_fingerprint(fn):
    # Body only, without docstring/location. This detects drift, not behavioral inequality.
    body=fn.body[:]
    if body and isinstance(body[0],ast.Expr) and isinstance(body[0].value,ast.Constant) and isinstance(body[0].value.value,str):
        body=body[1:]
    return hashlib.sha256(ast.dump(ast.Module(body=body,type_ignores=[]),include_attributes=False).encode()).hexdigest()


def anchors(node, fragments):
    # Specific, pinned resolver-branch witnesses; fail closed if source structure changes.
    code=ast.unparse(node)
    require(all(f in code for f in fragments), "resolver_branch_unqualified")


CALLS = (
    ("tokenizer_load","AutoTokenizer","from_pretrained",1,(),False),
    ("config_load","AutoConfig","from_pretrained",1,("trust_remote_code",),False),
    ("config_dict","config","to_dict",0,(),False),
    ("vocab","tokenizer","vocab",0,(),True),
    ("get_vocab","tokenizer","get_vocab",0,(),False),
    ("get_added_vocab","tokenizer","get_added_vocab",0,(),False),
    ("added_tokens_decoder","tokenizer","added_tokens_decoder",0,(),True),
    ("encode_default","tokenizer","encode",1,(),False),
    ("encode_no_special","tokenizer","encode",1,("add_special_tokens",),False),
    ("decode","tokenizer","decode",1,(),False),
)


def converter_witness(ts):
    classes=top_classes(ts["llama_base"],ts["llama_qwen"])
    name="Qwen3_5TextModel"
    require(any("Qwen3_5ForConditionalGeneration" in ast.unparse(x) for x in classes[name].decorator_list),"converter_registration")
    owners={}
    for method, bits in {
        "set_vocab":("self._set_vocab_gpt2()",),
        "_set_vocab_gpt2":("self.get_vocab_base()",),
        "get_vocab_base":("AutoTokenizer.from_pretrained(self.dir_model)","tokenizer.vocab","tokenizer.get_added_vocab()",
                          "tokenizer.added_tokens_decoder","tokenizer.decode(tokenizer.encode(token, add_special_tokens=False))"),
        "get_vocab_base_pre":("tokenizer.encode(chktxt)","sha256(str(chktok).encode()).hexdigest()"),
        "load_hparams":("AutoConfig.from_pretrained(dir_model, trust_remote_code=False).to_dict()","except Exception","json.load(f)"),
    }.items():
        owner,node=member(classes,name,method)
        anchors(node,bits)
        owners[method]=owner
    return {"class":name,"mro":mro(classes,name),"owners":owners,"config_fallback_present":True}


def qualify_side(ts, hp, side):
    old=side=="old"
    auto=ts[side+"_auto"]
    mapping=mapping_rows(assign(auto,"TOKENIZER_MAPPING_NAMES"))
    auto_classes=top_classes(auto)
    _,loader=member(auto_classes,"AutoTokenizer","from_pretrained")
    if old:
        # The declared Qwen2Tokenizer and default use_fast resolve the Fast alias in this branch.
        pair=mapping["qwen2"]
        require(isinstance(pair,ast.Tuple) and len(pair.elts)==2 and branch_name(pair.elts[0])==hp["declared_tokenizer"],"old_tokenizer_mapping")
        selected=branch_name(pair.elts[1])
        require(selected==hp["declared_tokenizer"]+"Fast","old_fast_mapping")
        anchors(loader,("kwargs.pop('use_fast', True)","config_tokenizer_class = tokenizer_config.get('tokenizer_class')",
                        "tokenizer_class_candidate = f'{config_tokenizer_class}Fast'",
                        "tokenizer_class = tokenizer_class_from_name(tokenizer_class_candidate)"))
        config_mapping=mapping_rows(assign(ts["old_config_auto"],"CONFIG_MAPPING_NAMES"))
        config_class="PretrainedConfig"
    else:
        selected=branch_name(mapping[hp["model_type"]])
        wrong=ast.literal_eval(assign(auto,"MODELS_WITH_INCORRECT_HUB_TOKENIZER_CLASS"))
        require(hp["model_type"] in wrong and selected!=hp["declared_tokenizer"],"new_override_mapping")
        anchors(loader,("_hub_class = tokenizer_config_class or getattr(config, 'tokenizer_class', None)",
                        "registered_class_name = TOKENIZER_MAPPING_NAMES.get(config_model_type).removesuffix('Fast')",
                        "registered_class_name if config_model_type in MODELS_WITH_INCORRECT_HUB_TOKENIZER_CLASS or config_model_name in MODELS_WITH_INCORRECT_HUB_TOKENIZER_CLASS else _hub_class",
                        "return tokenizer_class.from_pretrained(pretrained_model_name_or_path, *inputs, **kwargs)"))
        config_mapping=mapping_rows(assign(ts["new_config_mapping"],"CONFIG_MAPPING_NAMES"))
        config_class=branch_name(config_mapping[hp["model_type"]])
    class_trees=[ts[side+"_"+x] for x in ("auto","config_auto","config_base","tokenizer","backend","base")]
    if not old: class_trees.append(ts["new_config"])
    classes=top_classes(*class_trees)
    require(selected in classes and config_class in classes,"class_missing")
    result={}
    for key, cls, name, count, kws, prop in CALLS:
        cls={"config":config_class,"tokenizer":selected}.get(cls,cls)
        owner, fn=member(classes,cls,name)
        result[key]={"owner":owner,"shape_ok":shape(fn,count,kws,prop),"body_sha256":method_fingerprint(fn)}
        if key=="encode_default": result[key]["add_special_tokens_default"]=literal_default(fn,"add_special_tokens")
    return {"tokenizer_class":selected,"config_registered":hp["model_type"] in config_mapping,
            "config_class_for_shape":config_class,"tokenizer_mro":mro(classes,selected),"calls":result}


def naive_available(left,right):
    # Baseline policy sees only matching, syntactically bindable API names.
    return all(v["shape_ok"] for side in (left,right) for v in side["calls"].values())


def compare(left,right):
    complete=set(left["calls"])==set(right["calls"])=={x[0] for x in CALLS}
    shapes=complete and naive_available(left,right)
    reasons=[]
    if not shapes: reasons.append("api_shape_not_proven")
    for key in ("tokenizer_class","config_registered"):
        if left[key]!=right[key]: reasons.append(key+"_changed")
    changes=sorted(k for k in set(left["calls"]) & set(right["calls"])
                   if left["calls"][k]["body_sha256"]!=right["calls"][k]["body_sha256"])
    if changes: reasons.append("method_body_changed")
    if left["calls"].get("encode_default",{}).get("add_special_tokens_default") != right["calls"].get("encode_default",{}).get("add_special_tokens_default"):
        reasons.append("encode_default_changed")
    return {"naive_available":naive_available(left,right),"all_shapes_proven":shapes,
            "static_equivalence_claim_allowed":False, # even identical static evidence is not runtime proof
            "requires_runtime_review":bool(reasons),"reasons":reasons,"changed_method_bodies":changes}


def qualify(src,meta):
    require(set(src)==set(SOURCES) and set(meta)==set(META),"exact_members")
    ts={k:tree(checked(v,SOURCES[k][3])) for k,v in src.items()}
    for k,v in meta.items(): checked(v,META[k])
    hp=hp_summary(meta)
    witness=converter_witness(ts)
    old=qualify_side(ts,hp,"old"); new=qualify_side(ts,hp,"new")
    return {"scope":"Qwen3_5TextModel text tokenizer/config source contract; no wheel, torch, protobuf, mmproj or runtime proof",
            "metadata":hp,"converter":witness,"baseline":old,"candidate":new,"comparison":compare(old,new),
            "source_pins":{k:{"repo":v[0],"commit":v[1],"path":v[2],"git_blob_sha1":v[3]} for k,v in SOURCES.items()},
            "metadata_pins":META,"model_revision":MODEL_REV,"conversion_executed":False,"installation_approved":False,
            "weights_downloaded":False,"model_evaluated":False}


if __name__=="__main__":
    start=time.perf_counter()
    sources,metadata,total=collect()
    acquired=time.perf_counter()
    result=qualify(sources,metadata)
    result.update(source_bytes=total,source_files=len(sources),metadata_files=len(metadata),
                  fetch_seconds=round(acquired-start,6),static_seconds=round(time.perf_counter()-acquired,6))
    print(json.dumps(result,sort_keys=True))
