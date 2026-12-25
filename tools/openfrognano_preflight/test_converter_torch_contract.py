"""Synthetic local-file regression; never loads torch or any model."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import time
import unittest
import numpy as np
import converter_torch_contract as c

# Opaque fixed-width bytes, including BF16; numpy void views test exact byte
# preservation, not PyTorch arithmetic or BF16 support.
def doc(dtype,w):
    return {"a":{"dtype":dtype,"shape":[2],"data_offsets":[0,2*w]},
            "b":{"dtype":dtype,"shape":[2],"data_offsets":[2*w,4*w]}}
def encoded(value):
    return json.dumps(value,separators=(",",":")).encode()
def cases():
    for dtype,w in c.WIDTH.items():
        d=doc(dtype,w);payload=bytes((17*i+9)%256 for i in range(4*w))
        yield "valid_"+dtype,encoded(d),payload,True
        yield "reverse_"+dtype,encoded(dict(reversed(list(d.items())))),payload,True
        e=copy.deepcopy(d);e["a"]["shape"]=[];e["a"]["data_offsets"]=[0,w];e["b"]["shape"]=[3];e["b"]["data_offsets"]=[w,4*w]
        yield "scalar_"+dtype,encoded(e),payload,True
        e=copy.deepcopy(d);e["__metadata__"]={"description":"synthetic"}
        yield "metadata_"+dtype,encoded(e),payload,True
        e=copy.deepcopy(d);e["b"]["data_offsets"]=[w,3*w]
        yield "overlap_"+dtype,encoded(e),payload,False
        e=copy.deepcopy(d);e["b"]["data_offsets"]=[0,2*w]
        yield "alias_"+dtype,encoded(e),payload,False
        e=copy.deepcopy(d);del e["a"]
        yield "initial_gap_"+dtype,encoded(e),payload,False
        e=copy.deepcopy(d);del e["b"]
        yield "tail_"+dtype,encoded(e),payload,False
        e=copy.deepcopy(d);e["a"]["shape"]=[1];e["a"]["data_offsets"]=[0,w]
        yield "internal_gap_"+dtype,encoded(e),payload,False
        e=copy.deepcopy(d);e["a"]["data_offsets"]=[-w,w]
        yield "header_bytes_"+dtype,encoded(e),payload,False
        e=copy.deepcopy(d);e["b"]["data_offsets"]=[3*w,5*w]
        yield "overrun_"+dtype,encoded(e),payload,False
        e=copy.deepcopy(d);e["a"]["shape"]=[3]
        yield "shape_mismatch_"+dtype,encoded(e),payload,False
        e=copy.deepcopy(d);e["a"]["dtype"]="UNKNOWN"
        yield "unknown_dtype_"+dtype,encoded(e),payload,False
        e=copy.deepcopy(d);e["__metadata__"]={"not_string":1}
        yield "metadata_type_"+dtype,encoded(e),payload,False
        duplicate=encoded(d)[:-1]+b',"a":'+encoded(d["a"])+b"}"
        yield "duplicate_"+dtype,duplicate,payload,False
        e=copy.deepcopy(d);e["a"]["shape"]=[0];e["a"]["data_offsets"]=[0,0];e["b"]["shape"]=[4];e["b"]["data_offsets"]=[0,4*w]
        yield "empty_path_"+dtype,encoded(e),payload,False
        e=copy.deepcopy(d);e["a"]["shape"]=[-1]
        yield "inferred_shape_"+dtype,encoded(e),payload,False

def simulated_reader(path):
    """Numpy-only stand-in for pinned reader's parse/memmap/view/reshape.

    Source-like baseline: it does not enforce interval partition,
    duplicate-key or explicit non-negative shape rules. No upstream
    code is imported or rerun, and this is not a torch runtime result.
    """
    with open(path,"rb") as f:
        n=int.from_bytes(f.read(8),"little")
        raw=f.read(n)
    out={}
    for name,m in json.loads(raw).items():
        if name=="__metadata__":
            continue
        begin,end=m["data_offsets"];width=c.WIDTH[m["dtype"]]
        mm=np.memmap(path,mode="c",offset=8+n+begin,shape=end-begin)
        v=mm.view(np.dtype("V"+str(width))).reshape(tuple(m["shape"]))
        out[name]=v.tobytes()
        del v,mm
    return out

def try_read(path):
    try:
        return simulated_reader(path)
    except (ValueError,TypeError,KeyError,OSError,OverflowError):
        return None

def matrix():
    count=correct_base=correct_new=base_false_accept=new_false_accept=valid=valid_byte_checks=0
    base_seconds=new_seconds=0.0;misses={}
    digest=hashlib.sha256()
    with tempfile.TemporaryDirectory() as root:
        path=Path(root,"synthetic.safetensors")
        for label,header,payload,expected in cases():
            data=len(header).to_bytes(8,"little")+header+payload
            path.write_bytes(data)
            # Same immutable synthetic input and same mapping function.
            t=time.perf_counter();base=try_read(path);base_seconds+=time.perf_counter()-t
            t=time.perf_counter()
            try:
                c.guard_header(header,len(payload))
                new=try_read(path)
            except ValueError:
                new=None
            new_seconds+=time.perf_counter()-t
            count+=1;valid+=int(expected)
            correct_base+=int((base is not None)==expected)
            correct_new+=int((new is not None)==expected)
            if not expected and base is not None:
                base_false_accept+=1
                family=label.rsplit("_",1)[0] if not label.endswith(("F8_E4M3","F8_E5M2","F8_E8M0")) else label.rsplit("_",2)[0]
                misses[family]=misses.get(family,0)+1
            if not expected and new is not None:
                new_false_accept+=1
            if expected:
                # Independent expected bytes: Python slicing, not memmap/view.
                expect={name:payload[m["data_offsets"][0]:m["data_offsets"][1]] for name,m in json.loads(header).items() if name!="__metadata__"}
                assert new==base==expect,label
                for name in sorted(expect):
                    digest.update(expect[name]);valid_byte_checks+=1
            assert (new is not None)==expected,label
    return {"cases":count,"valid":valid,"baseline_correct":correct_base,"candidate_correct":correct_new,
            "baseline_false_accept":base_false_accept,"candidate_false_accept":new_false_accept,
            "valid_tensor_byte_checks":valid_byte_checks,"valid_bytes_sha256":digest.hexdigest(),
            "baseline_seconds":round(base_seconds,6),"candidate_seconds":round(new_seconds,6),
            "baseline_false_accept_families":misses,"numpy_version":np.__version__,
            "scope":"synthetic NumPy mapping+opaque byte views, not torch or actual model"}

class Tests(unittest.TestCase):
    def test_matrix(self):
        r=matrix()
        self.assertEqual(r["cases"],17*len(c.WIDTH))
        self.assertEqual(r["candidate_correct"],r["cases"])
        self.assertGreater(r["baseline_false_accept"],0)
        self.assertEqual(r["valid_tensor_byte_checks"],2*r["valid"])

    def test_overflow(self):
        h=encoded({"a":{"dtype":"F64","shape":[c.MAX_I64,2],"data_offsets":[0,8]}})
        with self.assertRaisesRegex(ValueError,"size_overflow"):
            c.guard_header(h,8)
    def test_bool_shape_and_offset(self):
        d=doc("I8",1);d["a"]["shape"]=[True,2]
        with self.assertRaisesRegex(ValueError,"shape"): c.guard_header(encoded(d),4)
        d=doc("I8",1);d["a"]["data_offsets"]=[False,2]
        with self.assertRaisesRegex(ValueError,"offset_schema"): c.guard_header(encoded(d),4)
    def test_utf8_only(self):
        with self.assertRaises(ValueError): c.guard_header(encoded(doc("I8",1)).decode().encode("utf-16le"),4)
    def test_metadata_duplicate_nested(self):
        raw=b'{"a":{"dtype":"I8","dtype":"I8","shape":[1],"data_offsets":[0,1]}}'
        with self.assertRaisesRegex(ValueError,"duplicate_key"): c.guard_header(raw,1)
    def test_nonfinite(self):
        with self.assertRaisesRegex(ValueError,"nonfinite"): c.guard_header(b'{"a":NaN}',1)
    def test_empty_legal_format_separate_path(self):
        raw=encoded({"a":{"dtype":"I8","shape":[0],"data_offsets":[0,0]},
                     "b":{"dtype":"I8","shape":[1],"data_offsets":[0,1]}})
        with self.assertRaisesRegex(ValueError,"empty_tensor_requires_separate_path"): c.guard_header(raw,1)
    def test_scalar_allowed(self):
        self.assertEqual(c.guard_header(encoded({"a":{"dtype":"F32","shape":[],"data_offsets":[0,4]}}),4)["tensors"],1)
    def test_exact_rewrite(self):
        self.assertEqual(c.exact_rewrite("a b",(("a","c"),)),"c b")
        with self.assertRaisesRegex(ValueError,"source_rewrite_anchor"): c.exact_rewrite("a a",(("a","c"),))
    def test_pin_required(self):
        with self.assertRaisesRegex(ValueError,"source_members"): c.qualify_sources({})
        with self.assertRaisesRegex(ValueError,"source_identity"): c.qualify_sources({k:b"" for k in c.SOURCES})

if __name__=="__main__":
    unittest.main()
