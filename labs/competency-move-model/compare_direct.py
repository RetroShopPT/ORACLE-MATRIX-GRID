"""Compare only one installed alternative, on the immutable preceding MOVE.B holdout.
No training, tool-assisted answers, production routing or private sample export.
The historical baseline is the identical direct prompt on the same holdout;
tokenizer/template/model differ; latency is sequential, not a simultaneous A/B.
"""
import argparse,datetime,gc,hashlib,json,os,statistics,sys,time
from pathlib import Path
from move_byte import solve,prompt,DIRECT,diagnostic

HERE=Path(__file__).parent
REV3="70d244cc86ccca08cf5af4e1e306ecf908b1ad5e"
SIZES={"model-00001-of-00002.safetensors":3441185608,"model-00002-of-00002.safetensors":622329984}
def read(p):return json.loads(Path(p).read_bytes())
def digest(o):return hashlib.sha256(json.dumps(o,sort_keys=True).encode()).hexdigest()
def save(p,o):
    with p.open("x",encoding="utf-8") as f:json.dump(o,f,indent=2,sort_keys=True);f.flush();os.fsync(f.fileno())
def qualify(f,b):
    if (f["admitted"] is not False or f["overlap"]!=0 or len(f["rows"])!=16
        or digest(f["rows"])!=f["sha256"] or digest(f["regression"])!=f["regression_sha256"]
        or b["holdout_sha256"]!=f["sha256"] or b["regression_sha256"]!=f["regression_sha256"]
        or b["status"]!="evaluated" or b["training"] is not False or b["max_new_tokens"]!=24
        or b["direct"]["total"]!=16 or b["direct"]["full"]!=0
        or b["regression"]["total"]!=4 or len(f["regression"])!=4
        or [list(solve(*r)) for r in f["rows"]]!=f["expected"]):
        raise ValueError("unqualified frozen baseline")
def compare(b,c,reg):
    old=b["direct"]["full"];new=c["full"]
    if old!=0:raise ValueError("paired gains only proven for zero-success baseline")
    return dict(baseline=old,candidate=new,gains=new,regressions=0,
        regression_baseline=b["regression"]["actual"],regression_candidate=reg,
        regression_aggregate_not_worse=reg>=b["regression"]["actual"],
        regression_no_lost_cases_proven=(reg==b["regression"]["total"] or b["regression"]["actual"]==0),
        model_weights_changed=False)
def run(root,baseline,wait):
    sys.path[:0]=[str(root/"oracle-fusion/fusion20-eval44"),str(root/"oracle-fusion"),str(root/"oracle-fusion/evolution-lab/competency-inherited-v44-20261221T20")]
    from independent_eval44 import REV,admission,priority,worker,gate,gpu,interactive_busy,Deferred,pad_rows,flags
    from oracle_routing_v1 import bridge
    from lineage import verify
    f=read(baseline/"evaluation-only.json")
    results=[read(p) for p in baseline.glob("result-*.json") if read(p).get("status")=="evaluated"]
    if len(results)!=1:raise ValueError("ambiguous baseline")
    b=results[0];qualify(f,b)
    line=f["lineage"];runs=root/"olie-specialist-c68k-arm64-v1/runs"
    assert b["model_revision"]==REV and b["adapter"]==line["parent"]
    assert verify(runs,line["child"],line["child_report_sha256"],REV,read(root/"oracle-fusion/fusion20-eval44/result.json"))==line
    if any(read(p).get("status")=="evaluated" for p in HERE.glob("result-*.json")):raise ValueError("already evaluated")
    q="RetroShopPT/ORACLE-MATRIX-GRID@1047f2b1cc45328cdcfb3753617dd060812c30ce"
    feedback=bridge.ask(None,None,"/project "+q+" MOVE.B short subtasks rejected")
    ev=dict(scope="fixed alternative model vs historical direct baseline, same frozen rows; no training",
        model="Qwen3-1.7B",model_revision=REV3,quantization="NF4_double_fp16",adapter=None,thinking=False,
        holdout_sha256=f["sha256"],regression_sha256=f["regression_sha256"],
        baseline=dict(model_revision=b["model_revision"],adapter=b["adapter"],direct=b["direct"],
            regression=b["regression"],generation_seconds=b["generation_seconds"]["direct"],
            batch_p50_seconds=b["batch_p50_seconds"]["direct"],batch_size=b["batch_size"],peak_bytes=b["peak_bytes"],
            load_seconds=b["load_seconds"]),
        oracle_prior=feedback["status"],max_new_tokens=24,regression_max_new_tokens=16,training=False,promoted=False,production_changed=False)
    os.environ.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",HF_HUB_DISABLE_TELEMETRY="1")
    try:
        worker.guard()
        with admission(root,wait) as (info,began):
            ev["admission"]=info
            import torch
            from transformers import AutoModelForCausalLM,AutoTokenizer,BitsAndBytesConfig
            if not torch.cuda.is_available():raise Deferred("cuda_unavailable")
            def check():
                priority(root)
                if time.monotonic()-began>100:raise Deferred("evaluation_budget")
                if interactive_busy(root):raise Deferred("interactive_telemetry_busy")
                temp,free,_=gpu()
                if temp>=70 or free<600:raise Deferred("evaluation_resource_gate")
                gate(root,began)
            torch.manual_seed(261221);torch.set_num_threads(4);torch.cuda.set_per_process_memory_fraction(.80)
            model=root/"hf/hub/models--Qwen--Qwen3-1.7B/snapshots"/REV3
            if any(not (model/n).is_file() or (model/n).stat().st_size!=s for n,s in SIZES.items()):
                raise Deferred("base_model_unavailable")
            check();t0=time.monotonic()
            tok=AutoTokenizer.from_pretrained(model,local_files_only=True,trust_remote_code=False)
            m=None
            try:
                m=AutoModelForCausalLM.from_pretrained(model,local_files_only=True,trust_remote_code=False,use_safetensors=True,
                    quantization_config=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type="nf4",bnb_4bit_use_double_quant=True,bnb_4bit_compute_dtype=torch.float16),device_map={"":0},dtype=torch.float16)
                m.eval();m.config.use_cache=True
                for p in m.parameters():p.requires_grad_(False)
                load_s=time.monotonic()-t0;check()
                pad=tok.pad_token_id if tok.pad_token_id is not None else tok.eos_token_id
                def encode(system,question):
                    return tok.apply_chat_template([{"role":"system","content":system},{"role":"user","content":question}],tokenize=True,add_generation_prompt=True,enable_thinking=False,return_tensors="pt")[0].tolist()
                prompts=[encode(DIRECT,prompt(*r)) for r in f["rows"]]
                regress=[encode("Solve the trace. Output only an unsigned decimal integer.",r["prompt"]) for r in f["regression"]]
                free,_=torch.cuda.mem_get_info();size=4 if free>=3*1024**3 else 2 if free>=2*1024**3 else 1
                torch.cuda.reset_peak_memory_stats()
                def generate(group,tokens):
                    check();p,mask,_=pad_rows(group,pad,left=True)
                    x=torch.tensor(p,device="cuda");attention=torch.tensor(mask,device="cuda")
                    t=time.monotonic();z=m.generate(x,attention_mask=attention,do_sample=False,max_new_tokens=tokens,pad_token_id=pad)
                    elapsed=time.monotonic()-t
                    out=tok.batch_decode(z[:,x.shape[1]:],skip_special_tokens=True);del x,attention,z
                    return out,elapsed
                decoded=[];times=[];decoded_reg=[]
                with torch.inference_mode():
                    for offset in range(0,len(prompts),size):
                        out,elapsed=generate(prompts[offset:offset+size],24);decoded.extend(out);times.append(elapsed)
                    candidate,_=diagnostic(f["rows"],decoded)
                    for offset in range(0,len(regress),size):
                        out,_=generate(regress[offset:offset+size],16);decoded_reg.extend(out)
                    reg=sum(flags(f["regression"],decoded_reg)["semantic"])
                check()
                ev.update(status="evaluated",direct=candidate,comparison=compare(b,candidate,reg),
                    batch_size=size,generation_seconds=round(sum(times),3),batch_p50_seconds=round(statistics.median(times),3),
                    load_seconds=round(load_s,3),peak_bytes=torch.cuda.max_memory_allocated(),
                    same_batch_size=(size==b["batch_size"]),latency_scope="sequential generation only; model/tokenizer differ, no TTFT/E2E")
            finally:
                if m is not None:del m
                gc.collect();torch.cuda.empty_cache()
    except Deferred as e:ev.update(status="deferred",reason=str(e))
    except (ValueError,OSError,RuntimeError) as e:ev.update(status="blocked",reason=type(e).__name__)
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    save(HERE/f"result-{stamp}.json",ev)
    print(json.dumps(ev),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--root",type=Path,required=True);p.add_argument("--baseline",type=Path,required=True);p.add_argument("--wait",type=int,default=90);a=p.parse_args()
    run(a.root,a.baseline,a.wait)
