"""Pinned source review and conservative metadata guard for local byte mapping.

No torch import, wheels, model download, conversion or inference. Only the
ordinary, non-empty byte-addressable safetensors path is in scope. This is
not an implementation of the complete safetensors format or torch API.
"""
from __future__ import annotations
import hashlib
import json
import time
import urllib.request

TORCH = "pytorch/pytorch"
OLD = "70d99e998b4955e0049d13a98d77ae1b14db1f45"
NEW = "27e20e8715c941909a0fabc8d9efb408936a04b1"
LLAMA = "ggml-org/llama.cpp"
LLAMA_REV = "7b923e60af99239b876f33c192b736623ab573cf"
SOURCES = {
    "old_conversions": (TORCH, OLD, "aten/src/ATen/native/TensorConversions.cpp", "909381ce5ed30c6582a7b37bd79a116be2d7f0ec"),
    "new_conversions": (TORCH, NEW, "aten/src/ATen/native/TensorConversions.cpp", "94db4611ca93b1921671de6e8d37f86aecb971e8"),
    "old_numpy": (TORCH, OLD, "torch/csrc/utils/tensor_numpy.cpp", "1813d623af5e9c01e8ac6dc8fde8b70ad8e0eef3"),
    "new_numpy": (TORCH, NEW, "torch/csrc/utils/tensor_numpy.cpp", "6478b26b5bb542c72f004966b1bab5680ea92cbf"),
    "old_binding": (TORCH, OLD, "torch/csrc/autograd/python_torch_functions_manual.cpp", "79739b6e459d2c4b837066e4f0aaea7b27058de0"),
    "new_binding": (TORCH, NEW, "torch/csrc/autograd/python_torch_functions_manual.cpp", "685a7d4037bf40287d805c85e0b96f1ba1750893"),
    "new_exception": (TORCH, NEW, "torch/csrc/Exceptions.h", "b82d79fab5d4934099ff44d0c0a015a691c928e6"),
    "new_range_forward": (TORCH, NEW, "c10/util/irange.h", "c9dd7e574e120f00519c821c12f0e32cb6c6ecea"),
    "new_range": (TORCH, NEW, "torch/headeronly/util/irange.h", "0d1bf4423877cd14d74a841ef374160110d17095"),
    "llama_base": (LLAMA, LLAMA_REV, "conversion/base.py", "fd644cb37cdfffffba74c431cd554170bbc2daa7"),
    "llama_utility": (LLAMA, LLAMA_REV, "gguf-py/gguf/utility.py", "154351d8ed63c50f8a66cc0bb9152ec020414077"),
    "format_readme": ("safetensors/safetensors", "079781fd0dc455ba0fe851e2b4507c33d0c0d407", "README.md", "63b6b220d1ab64b6292ba21dc0804179715c0453"),
}
MAX_BLOB = 512 * 1024
MAX_TOTAL = 1024 * 1024
MAX_HEADER = 16 * 1024 * 1024
MAX_I64 = (1 << 63) - 1
# Byte widths of the converter's explicit local reader dtype map. This does
# not claim arithmetic or native numpy support for BF16 or float8.
WIDTH = {"F64":8,"F32":4,"F16":2,"BF16":2,"I64":8,"I32":4,"I16":2,
         "I8":1,"U8":1,"BOOL":1,"F8_E4M3":1,"F8_E5M2":1,"F8_E8M0":1}

def require(ok, reason):
    if not ok:
        raise ValueError(reason)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def blob_sha(raw):
    return hashlib.sha1(f"blob {len(raw)}\0".encode("ascii") + raw).hexdigest()

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise ValueError("unexpected_source_redirect")

def fetch(url, limit):
    req=urllib.request.Request(url,headers={"User-Agent":"MatrixGrid-torch-contract"})
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=12) as res:
        require(res.geturl()==url and res.status==200,"source_url")
        raw=res.read(limit+1)
    require(len(raw)<=limit,"source_size")
    return raw

def collect(reader=fetch):
    src={}
    total=0
    for name,(repo,rev,path,pin) in SOURCES.items():
        raw=reader(f"https://raw.githubusercontent.com/{repo}/{rev}/{path}",MAX_BLOB)
        require(type(raw) is bytes and len(raw)<=MAX_BLOB and blob_sha(raw)==pin,"source_identity:"+name)
        total+=len(raw);require(total<=MAX_TOTAL,"source_budget")
        src[name]=raw
    return src

def span(text,start,end):
    # Fixed line numbers for immutable blobs; end exclusive.
    return "\n".join(text.splitlines()[start-1:end-1]).strip()

def exact_rewrite(old, changes):
    for before,after in changes:
        require(old.count(before)==1,"source_rewrite_anchor")
        old=old.replace(before,after,1)
    return old

LOOP=("for (int64_t dim_idx = 0; dim_idx < ndim - 1; dim_idx++)",
      "for (const auto dim_idx : c10::irange(ndim - 1))")
# Only the declared source substitutions are normalized. No general C++
# whitespace/comment stripping, code execution or claim of semantics.
SPANS = {
    "view_dtype": ("conversions",(872,962),(896,986),()),
    "downsize": ("conversions",(809,835),(833,859),(LOOP,)),
    "upsize": ("conversions",(835,872),(859,896),(LOOP,)),
    "from_numpy": ("numpy",(222,283),(217,278),(("[obj](void* data)", "[obj](void* /*data*/)"),)),
    "to_numpy": ("numpy",(126,212),(122,207),(("if (!py_tensor)\n    throw python_error();","TORCH_CHECK_PYTHON(py_tensor);"),)),
    "aten_to_numpy_dtype": ("numpy",(283,319),(278,314),()),
    "numpy_to_aten_dtype": ("numpy",(319,383),(314,377),(("if (!pytype)\n    throw python_error();","TORCH_CHECK_PYTHON(pytype);"),)),
    "from_numpy_binding": ("binding",(143,150),(136,143),(("PyObject* module,","PyObject* /*module*/,"),)),
}

def qualify_sources(sources):
    require(set(sources)==set(SOURCES),"source_members")
    for n,raw in sources.items():
        require(type(raw) is bytes and len(raw)<=MAX_BLOB and blob_sha(raw)==SOURCES[n][3],"source_identity:"+n)
    require(sum(map(len,sources.values()))<=MAX_TOTAL,"source_budget")
    t={k:v.decode("utf-8") for k,v in sources.items()}
    for key,anchors in {
        "llama_base": ("torch.from_numpy(byteswap_tensor(tensor.mmap_bytes(), numpy_dtype)).view(dtype).reshape(tensor.shape)",
                       "torch.empty(size=shape, dtype=dtype, device=\"meta\")","if sys.byteorder == 'big':"),
        "llama_utility": ("np.memmap(self.data_range.filename, mode='c', offset=self.data_range.offset, shape=self.data_range.size)",
                          'data_start_offset + meta["data_offsets"][0]','meta["data_offsets"][1] - meta["data_offsets"][0]'),
        "format_readme": ("cannot contain holes","Little-endian","0-rank Tensors","Empty tensors"),
        "new_exception": ("#define TORCH_CHECK_PYTHON(cond)", "C10_UNLIKELY_OR_CONST(!(cond))", "throw python_error();"),
        "new_range_forward": ("#include <torch/headeronly/util/irange.h>",),
        "new_range": ("return {Integer(), end};","return is_negative(other.value) || value == other.value;","++value;"),
    }.items():
        require(all(a in t[key] for a in anchors),"source_path:"+key)
    for k in ("old_binding","new_binding"):
        require('{"from_numpy", THPVariable_from_numpy, METH_STATIC | METH_O, nullptr}' in t[k],"binding_registration")
    rows={}
    for name,(file,old_range,new_range,changes) in SPANS.items():
        left=span(t["old_"+file],*old_range);right=span(t["new_"+file],*new_range)
        require(left and right,"empty_span")
        normalized=exact_rewrite(left,changes)
        rows[name]={"baseline_sha256":sha(left.encode()),"candidate_sha256":sha(right.encode()),
                    "identical_raw":left==right,"declared_substitutions":len(changes),
                    "matches_after_declared_substitutions":normalized==right}
    return {"source_pins":{n:{"repo":p[0],"commit":p[1],"path":p[2],"git_blob_sha1":p[3]} for n,p in SOURCES.items()},
            "source_bytes":sum(map(len,sources.values())),"spans":rows,
            "all_selected_spans_accounted_for":all(x["matches_after_declared_substitutions"] for x in rows.values()),
            "scope":"Byte-addressable local numpy -> tensor view(dtype) source spans; not generated bindings, wheel ABI, all conversion paths or runtime equivalence.",
            "conversion_executed":False,"torch_imported":False,"wheel_downloaded":False,"installation_approved":False}

def unique_pairs(items):
    d={}
    for k,v in items:
        require(k not in d,"duplicate_key")
        d[k]=v
    return d

def reject_nonfinite(value):
    raise ValueError("nonfinite")

def guard_header(raw, payload_size):
    """Validate metadata-only before the local non-empty mapped reader.
    
    Payload size comes from a separately verified file handle. Offsets are
    relative to the payload. This cannot replace source-byte/handle guards.
    Reject valid but unsupported empty tensors in this trial path.
    """
    require(type(raw) is bytes and 0<len(raw)<=MAX_HEADER and raw.startswith(b"{"),"header")
    require(type(payload_size) is int and 0<payload_size<=MAX_I64,"payload_size")
    try:
        doc=json.loads(raw.decode("utf-8"),object_pairs_hook=unique_pairs,parse_constant=reject_nonfinite)
    except (UnicodeError, RecursionError, TypeError) as exc:
        raise ValueError("json") from exc
    require(type(doc) is dict,"header_schema")
    intervals=[]
    for name,meta in doc.items():
        if name=="__metadata__":
            require(type(meta) is dict and all(type(k) is str and type(v) is str for k,v in meta.items()),"metadata_schema")
            continue
        require(type(meta) is dict and set(meta)=={"dtype","shape","data_offsets"},"tensor_schema")
        dtype,shape,off=meta["dtype"],meta["shape"],meta["data_offsets"]
        require(type(dtype) is str and dtype in WIDTH,"unsupported_dtype")
        require(type(shape) is list and len(shape)<=64 and all(type(d) is int and 0<=d<=MAX_I64 for d in shape),"shape")
        require(all(d>0 for d in shape),"empty_tensor_requires_separate_path")
        n=WIDTH[dtype]
        for d in shape:
            require(n<=MAX_I64//d,"size_overflow")
            n*=d
        require(type(off) is list and len(off)==2 and all(type(x) is int for x in off),"offset_schema")
        begin,end=off
        require(0<=begin<end<=payload_size,"offset_bounds")
        require(end-begin==n,"byte_count")
        intervals.append((begin,end,name))
    require(intervals,"no_tensors")
    position=0
    for begin,end,_ in sorted(intervals):
        require(begin==position,"payload_gap_or_overlap")
        position=end
    require(position==payload_size,"payload_tail")
    return {"tensors":len(intervals),"payload_bytes":position}

if __name__=="__main__":
    start=time.perf_counter();source=collect();loaded=time.perf_counter()
    report=qualify_sources(source)
    report.update(fetch_seconds=round(loaded-start,6),static_seconds=round(time.perf_counter()-loaded,6))
    print(json.dumps(report,sort_keys=True))
