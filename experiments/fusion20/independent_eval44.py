"""Independent fresh-v44 adapter audit, no training or production mutation."""
import argparse,contextlib,gc,hashlib,json,os,sys,time
from pathlib import Path
from verify_trace44 import make_holdout,reference,verified_batch,operand_key,cur,worker,ROOT,HERE
sys.path.insert(0,str(ROOT/"xld"))
from oracle_priority import training_blocked
from guard import REV,lock,gate,gpu
from interactive_guard import interactive_busy
from oracle_batching import pad_rows
from curriculum import flags,parse_answer
from output_diagnostics import diagnose

class Deferred(RuntimeError):pass

def paused(root):
    return any((p/"PAUSE").exists() for p in (root,root/"olie53",root/"olie-technical-v21",
          root/"olie-specialist-c68k-arm64-v1",root/"oracle-fusion"/"evolution-lab",HERE))

def priority(root):
    if paused(root) or training_blocked(root):raise Deferred("pause_or_interactive_priority")

@contextlib.contextmanager
def admission(root,wait=90):
    # No priority lock or training flag is held while waiting for natural safe point.
    start=time.monotonic();attempts=0
    with contextlib.ExitStack() as stack:
        while True:
            priority(root)
            attempts+=1
            try:
                stack.enter_context(lock(root/"xld"/"worker.lock"))
                break
            except OSError:
                remaining=wait-(time.monotonic()-start)
                if remaining<=0:raise Deferred("worker_lock_timeout")
                time.sleep(min(.75,remaining))
        priority(root)
        began=time.monotonic()
        try:gate(root,began,True)
        except (OSError,ValueError,RuntimeError) as e:
            raise Deferred("initial_resource_gate") from e
        yield dict(attempts=attempts,wait_seconds=round(began-start,3)),began

def sample(report):
    b=verified_batch(report,cur.batch)
    original=[r for rows in b.values() for r in rows]
    prev,_=make_holdout(original)
    prev2,_=make_holdout(original+prev,seed=6102027)
    candidates,cases=make_holdout(original+prev+prev2,seed=6102028)
    indexes=[10*op+j for op in range(10) for j in range(2)]
    rows=[candidates[i] for i in indexes];selected=[cases[i] for i in indexes]
    assert len({operand_key(r) for r in rows})==20
    assert not {operand_key(r) for r in rows}&{operand_key(r) for r in original+prev+prev2}
    want=reference(selected)
    assert [r["answer"] for r in rows]==want
    return rows,selected

def aggregate(rows,before,after):
    a=flags(rows,before);b=flags(rows,after)
    return dict(total=len(rows),baseline=sum(a["semantic"]),candidate=sum(b["semantic"]),
        exact_before=sum(a["exact"]),exact_after=sum(b["exact"]),
        gains=sum(not x and y for x,y in zip(a["semantic"],b["semantic"])),
        regressions=sum(x and not y for x,y in zip(a["semantic"],b["semantic"])),
        before_diagnostics=diagnose(rows,before,a,parse_answer),
        after_diagnostics=diagnose(rows,after,b,parse_answer))

def compare_models(root,adapter,rows,began,budget=100):
    # Same tokenizer, prompt, generation settings and 4-bit policy as worker.
    os.environ.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",HF_HUB_DISABLE_TELEMETRY="1")
    import torch
    from transformers import AutoModelForCausalLM,AutoTokenizer,BitsAndBytesConfig
    from peft import PeftModel,prepare_model_for_kbit_training
    if not torch.cuda.is_available():raise Deferred("cuda_unavailable")
    def check():
        priority(root)
        if time.monotonic()-began>budget:raise Deferred("evaluation_budget")
        if interactive_busy(root):raise Deferred("interactive_telemetry_busy")
        temp,free,_=gpu()
        if temp>=70 or free<600:raise Deferred("evaluation_resource_gate")
        gate(root,began)
    torch.manual_seed(261219);torch.set_num_threads(4);torch.cuda.set_per_process_memory_fraction(.80)
    model=root/"hf"/"hub"/"models--Qwen--Qwen2.5-Coder-1.5B-Instruct"/"snapshots"/REV
    if (model/"model.safetensors").stat().st_size!=3087467144:raise Deferred("base_model_unavailable")
    check();t0=time.monotonic()
    tok=AutoTokenizer.from_pretrained(model,local_files_only=True,trust_remote_code=False)
    m=None
    try:
        m=AutoModelForCausalLM.from_pretrained(model,local_files_only=True,trust_remote_code=False,use_safetensors=True,
            quantization_config=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type="nf4",bnb_4bit_use_double_quant=True,bnb_4bit_compute_dtype=torch.float16),device_map={"":0},dtype=torch.float16)
        m=prepare_model_for_kbit_training(m,use_gradient_checkpointing=False)
        m=PeftModel.from_pretrained(m,adapter,is_trainable=False,local_files_only=True)
        m.eval();m.config.use_cache=True
        load_s=time.monotonic()-t0
        check()
        pad=tok.pad_token_id if tok.pad_token_id is not None else tok.eos_token_id
        prompts=[tok.apply_chat_template([{"role":"system","content":"Solve the trace. Output only an unsigned decimal integer."},
                  {"role":"user","content":r["prompt"]}],tokenize=True,add_generation_prompt=True,return_tensors="pt")[0].tolist() for r in rows]
        result={"baseline":[],"candidate":[]};seconds={"baseline":0.0,"candidate":0.0}
        free,_=torch.cuda.mem_get_info()
        size=min(4,4 if free>=3*1024**3 else 2 if free>=2*1024**3 else 1)
        torch.cuda.reset_peak_memory_stats()
        with torch.inference_mode():
            for offset in range(0,len(rows),size):
                p,mask,_=pad_rows(prompts[offset:offset+size],pad,left=True)
                x=torch.tensor(p,device="cuda");attention=torch.tensor(mask,device="cuda")
                order=("baseline","candidate") if (offset//size)%2==0 else ("candidate","baseline")
                for name in order:
                    check();started=time.monotonic()
                    cm=m.disable_adapter() if name=="baseline" else contextlib.nullcontext()
                    with cm:
                        z=m.generate(x,attention_mask=attention,do_sample=False,max_new_tokens=16,pad_token_id=pad)
                        out=tok.batch_decode(z[:,x.shape[1]:],skip_special_tokens=True)
                    seconds[name]+=time.monotonic()-started
                    result[name].extend(out)
                    del z,out
                del x,attention
        check()
        return dict(score=aggregate(rows,result["baseline"],result["candidate"]),
            load_seconds=round(load_s,3),generation_seconds={k:round(v,3) for k,v in seconds.items()},
            batch_size=size,peak_bytes=torch.cuda.max_memory_allocated())
    finally:
        if m is not None:del m
        gc.collect()
        torch.cuda.empty_cache()

def run(report_path,wait=90):
    if not __debug__:raise RuntimeError("assertions required")
    report=json.loads(report_path.read_bytes())
    if not (report.get("evaluation_scope")=="v44_m68k" and report.get("prior_experimental") is False
            and report.get("accepted_experimental") is True and report.get("adapter_saved") is True
            and report.get("revision")==REV and report.get("practice_replay_ids")==[]):
        raise ValueError("fresh provenanced candidate required")
    adapter=report_path.parent/"adapter"
    if not (adapter/"adapter_model.safetensors").is_file():raise ValueError("adapter unavailable")
    worker.guard();priority(ROOT)
    rows,cases=sample(report)
    evidence=dict(scope="new scoped independent model holdout",candidate=report_path.parent.name,
        holdout_sha256=hashlib.sha256(json.dumps(rows,sort_keys=True).encode()).hexdigest(),
        adapter_sha256=hashlib.sha256((adapter/"adapter_model.safetensors").read_bytes()).hexdigest(),
        report_sha256=hashlib.sha256(report_path.read_bytes()).hexdigest(),
        candidate_overlap=0,previous_experiment_overlap=0,c_reference=len(cases),training=False,promoted=False)
    try:
        with admission(ROOT,wait) as (info,began):
            evidence["admission"]=info
            evidence["comparison"]=compare_models(ROOT,adapter,rows,began)
            evidence["status"]="evaluated"
    except Deferred as e:
        evidence.update(status="deferred",reason=str(e))
    return evidence

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("report",type=Path);p.add_argument("--wait",type=int,default=90,choices=(0,30,60,90))
    a=p.parse_args()
    print(json.dumps(run(a.report,a.wait),sort_keys=True))
