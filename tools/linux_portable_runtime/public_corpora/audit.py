"""Read-only local corpus audit: aggregate counts, no raw content or model changes."""
import argparse, datetime, hashlib, json, os, re, unicodedata
from pathlib import Path
from collections import Counter

def fingerprint(value):
    if not isinstance(value,str) or not value.strip(): return None
    # NFC + newline normalization; preserve code indentation and case.
    value=unicodedata.normalize("NFC",value.replace("\r\n","\n").replace("\r","\n")).strip()
    return hashlib.sha256(value.encode("utf-8")).digest()

def scan_jsonl(path, prompt_key):
    seen=set(); duplicate=0; invalid=0; missing=0; count=0; fields=Counter()
    with path.open(encoding="utf-8") as file:
        for line in file:
            count+=1
            try:
                row=json.loads(line)
                if not isinstance(row,dict): raise ValueError("not object")
            except (ValueError,TypeError):
                invalid+=1; continue
            fields.update(row.keys())
            h=fingerprint(row.get(prompt_key))
            if h is None: missing+=1; continue
            if h in seen: duplicate+=1
            seen.add(h)
    return {"rows":count,"invalid":invalid,"missing_key":missing,"duplicate_exact_key_rows":duplicate,
            "unique_key_count":len(seen),"fields":sorted(fields)},seen

def scan_parquet(path):
    import pyarrow.parquet as pq
    pf=pq.ParquetFile(path)
    cols=pf.schema_arrow.names
    code=next((x for x in ("func_code_string","code","whole_func_string") if x in cols),None)
    repo=next((x for x in ("repository_name","repo","repo_name") if x in cols),None)
    if code is None or repo is None: raise ValueError("expected schema unavailable")
    codes=set(); repos=set(); missing=0; duplicates=0
    for batch in pf.iter_batches(batch_size=2048,columns=[code,repo],use_threads=False):
        for c,r in zip(batch.column(batch.schema.get_field_index(code)).to_pylist(),batch.column(batch.schema.get_field_index(repo)).to_pylist()):
            h=fingerprint(c)
            if h is None: missing+=1
            else:
                if h in codes: duplicates+=1
                codes.add(h)
            if isinstance(r,str):repos.add(r)
    return {"rows":pf.metadata.num_rows,"fields":cols,"unique_code":len(codes),"missing_code":missing,"duplicate_exact_code_rows":duplicates,"unique_repository_count":len(repos)},codes,repos

def synth_audit(root):
    counts={}; identities={}; groups={}
    for split in ("train","validation","test"):
        path=root/(split+".jsonl")
        ids=set(); keys=set(); count=0; wrong_split=0
        with path.open(encoding="utf-8") as file:
            for line in file:
                x=json.loads(line);count+=1
                if x["split"]!=split: wrong_split+=1
                ids.add(x["id"])
                keys.add(json.dumps([x[k] for k in ("domain","operation","a","b")],sort_keys=True))
        counts[split]={"rows":count,"unique_ids":len(ids),"unique_exact_inputs":len(keys),"wrong_split":wrong_split}
        identities[split]=ids;groups[split]=keys
    intersections={}
    for x,y in (("train","validation"),("train","test"),("validation","test")):
        intersections[x+"__"+y]={"ids":len(identities[x]&identities[y]),"exact_input_keys":len(groups[x]&groups[y])}
    return {"splits":counts,"overlap":intersections}

def audit(root,synthetic_root):
    result={"timestamp_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"files":[],"training_admitted":False}
    manifest=json.loads((root/"manifest.json").read_text())
    stage=json.loads((root/"stage-result.json").read_text())
    verified={(r["dataset"],r["file"]) for r in stage["records"] if r["status"] in ("verified","already_verified")}
    prompts={}; code_sets={}; repo_sets={}
    prompt_keys={"codeparrot/codecomplex":"problem","ise-uiuc/Magicoder-OSS-Instruct-75K":"problem","m-a-p/CodeFeedback-Filtered-Instruction":"query"}
    for s in manifest:
        for name,digest,size,split in s["files"]:
            if split=="metadata":continue
            if (s["id"],name) not in verified:raise RuntimeError("unverified corpus")
            path=root/"raw-quarantine"/s["id"].replace("/","--")/s["revision"]/name
            rec={"dataset":s["id"],"file":name,"split":split}
            with path.open("rb") as file:
                if hashlib.file_digest(file,"sha256").hexdigest()!=digest:raise RuntimeError("digest changed")
            if path.suffix==".jsonl":
                summary,keys=scan_jsonl(path,prompt_keys[s["id"]]);prompts[s["id"]]=keys
            elif path.suffix==".parquet":
                summary,keys,repos=scan_parquet(path);code_sets[split]=keys;repo_sets[split]=repos
            else:raise ValueError("unsupported format")
            rec.update(summary);result["files"].append(rec)
            print(json.dumps(rec),flush=True)
    result["instruction_overlap_exact"]={x+"__"+y:len(prompts[x]&prompts[y]) for i,x in enumerate(prompts) for y in list(prompts)[i+1:]}
    result["codesearchnet_overlap_exact"]={x+"__"+y:{"code":len(code_sets[x]&code_sets[y]),"repositories":len(repo_sets[x]&repo_sets[y])} for i,x in enumerate(code_sets) for y in list(code_sets)[i+1:]}
    result["synthetic_numeric"]=synth_audit(synthetic_root)
    result["limitations"]=["Exact text hashes only, not semantic deduplication.","Numeric synthetic schema is not directly comparable with public code corpora.","Private Windows evaluation overlap and per-example licenses not established.","No corpus is admitted to training; raw source partitions preserved."]
    temp=root/"audit-result.json.tmp";temp.write_text(json.dumps(result,indent=2)+"\n")
    os.replace(temp,root/"audit-result.json")
    print(json.dumps({k:v for k,v in result.items() if k!="files"}),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--root",type=Path,required=True);p.add_argument("--synthetic-root",type=Path,required=True);a=p.parse_args()
    os.umask(0o077);audit(a.root,a.synthetic_root)
