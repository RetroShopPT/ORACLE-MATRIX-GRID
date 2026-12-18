"""OLIE v2.1 per-domain QLoRA worker. No production promotion."""
import argparse,datetime as dt,json,math,os,pathlib,platform,time
from curriculum import DOMAINS,bank,audit,batch,digest,flags,compare,batch_fingerprint
from guard import REV,gate,lock
def select_domain(state):
    return DOMAINS[sum(p.is_dir() for p in state.glob("????-??-??"))%len(DOMAINS)]
def report_write(dest,name,data):
    staging=dest/(name+".tmp")
    with staging.open("x",encoding="utf-8") as f:json.dump(data,f,indent=2);f.flush();os.fsync(f.fileno())
    os.replace(staging,dest/name)
def tick(root):
    if platform.system()!="Windows":return {"status":"Windows deployment only"}
    if root.drive.upper()!="E:":raise ValueError("E: required")
    state=root/"olie-technical-v21"/"runs";state.mkdir(exist_ok=True,parents=True)
    day=dt.datetime.now(dt.timezone.utc).date().isoformat()
    dest=state/day
    if (root/"olie-technical-v2"/"runs"/day).exists() or dest.exists():return {"status":"daily_llm_quota","utc_day":day}
    if (state.parent/"PAUSE").exists():return {"status":"paused"}
    start=time.monotonic()
    try:
        with lock(root/"xld"/"worker.lock"):
            if (root/"olie-technical-v2"/"runs"/day).exists() or dest.exists():return {"status":"daily_llm_quota","utc_day":day}
            try:gate(root,start,True)
            except (OSError,ValueError,RuntimeError):return {"status":"resource_deferred"}
            model=root/"hf"/"hub"/"models--Qwen--Qwen2.5-Coder-1.5B-Instruct"/"snapshots"/REV
            if (model/"model.safetensors").stat().st_size!=3087467144:return {"status":"model_unavailable"}
            domain=select_domain(state);dest.mkdir()
            try:return trial(root,state,dest,model,domain,day,start)
            except Exception as e:
                report_write(dest,"failure.json",dict(status="failed",error=type(e).__name__,domain=domain,observed_at=dt.datetime.now(dt.timezone.utc).isoformat()));raise
    except OSError:return {"status":"lock_or_resource_unavailable"}
def trial(root,state,dest,model,domain,day,start):
    os.environ.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",HF_HUB_DISABLE_TELEMETRY="1")
    import torch
    from transformers import AutoModelForCausalLM,AutoTokenizer,BitsAndBytesConfig
    from peft import get_peft_model,prepare_model_for_kbit_training,LoraConfig,PeftModel
    if not torch.cuda.is_available():raise RuntimeError("CUDA unavailable")
    torch.manual_seed(261219);torch.set_num_threads(2);torch.cuda.set_per_process_memory_fraction(.70)
    data=bank();fingerprint=audit(data);b=batch(data,domain,day)
    tok=AutoTokenizer.from_pretrained(model,local_files_only=True,trust_remote_code=False)
    m=AutoModelForCausalLM.from_pretrained(model,local_files_only=True,trust_remote_code=False,use_safetensors=True,quantization_config=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type="nf4",bnb_4bit_use_double_quant=True,bnb_4bit_compute_dtype=torch.float16),device_map={"":0},torch_dtype=torch.float16)
    m=prepare_model_for_kbit_training(m,use_gradient_checkpointing=False)
    prior=None
    for p in sorted(state.glob("????-??-??/report.json"),reverse=True):
        try:
            r=json.loads(p.read_text())
            if r.get("domain")==domain and r.get("accepted_experimental") is True and r.get("bank_sha256")==fingerprint and r.get("revision")==REV and (p.parent/"adapter"/"adapter_model.safetensors").is_file():prior=p.parent/"adapter";break
        except (OSError,ValueError):continue
    if prior:m=PeftModel.from_pretrained(m,prior,is_trainable=True)
    else:m=get_peft_model(m,LoraConfig(r=4,lora_alpha=8,lora_dropout=0.,target_modules=["q_proj","v_proj"],task_type="CAUSAL_LM"))
    def ids(q):
        return tok.apply_chat_template([{"role":"system","content":"Solve the trace. Output only an unsigned decimal integer."},{"role":"user","content":q}],tokenize=True,add_generation_prompt=True,return_tensors="pt").to("cuda")
    def evaluate():
        m.eval();m.config.use_cache=True;res={}
        with torch.inference_mode():
            for s in ("validation","test"):
                outputs=[]
                for r in b[s]:
                    gate(root,start);x=ids(r["prompt"])
                    z=m.generate(x,attention_mask=torch.ones_like(x),do_sample=False,max_new_tokens=16,pad_token_id=tok.eos_token_id)
                    outputs.append(tok.decode(z[0,x.shape[1]:],skip_special_tokens=True))
                res[s]=flags(b[s],outputs)
        return res
    before=evaluate();m.train();m.config.use_cache=False
    params=[p for p in m.parameters() if p.requires_grad];opt=torch.optim.AdamW(params,lr=1e-4)
    torch.cuda.reset_peak_memory_stats()
    for r in b["train"]:
        gate(root,start);x=ids(r["prompt"]);y=tok(r["answer"]+tok.eos_token,add_special_tokens=False,return_tensors="pt").input_ids.cuda()
        joined=torch.cat([x,y],dim=1);labels=joined.clone();labels[:,:x.shape[1]]=-100
        opt.zero_grad(set_to_none=True);loss=m(input_ids=joined,labels=labels).loss
        if not math.isfinite(loss.item()):raise RuntimeError("loss")
        loss.backward();torch.nn.utils.clip_grad_norm_(params,1.);opt.step()
    after=evaluate();report=compare(before,after);gate(root,start)
    if report["accepted_experimental"]:m.save_pretrained(dest/"adapter",safe_serialization=True)
    report.update(domain=domain,bank_sha256=fingerprint,batch_sha256=digest(b),batch_split_sha256=batch_fingerprint(b),evaluation_scope="reused_finite_synthetic_bank",revision=REV,observed_at=dt.datetime.now(dt.timezone.utc).isoformat(),train=40,adapter_saved=report["accepted_experimental"],prior_experimental=prior is not None,peak_bytes=torch.cuda.max_memory_allocated(),seconds=round(time.monotonic()-start,2))
    report_write(dest,"report.json",report);return report
def main():
    p=argparse.ArgumentParser();p.add_argument("command",choices=["catalog","tick","status"]);p.add_argument("--root",type=pathlib.Path,required=True);a=p.parse_args();root=a.root.resolve()
    if a.command=="catalog":
        data=bank();r=dict(total=len(data),sha256=audit(data),domains={d:{s:sum(x["domain"]==d and x["split"]==s for x in data) for s in ("train","validation","test")} for d in DOMAINS})
    elif a.command=="tick":r=tick(root)
    else:
        state=root/"olie-technical-v21"/"runs"
        r=dict(next_domain=select_domain(state),runs=[p.name for p in sorted(state.glob("????-??-??"))],paused=(state.parent/"PAUSE").exists())
    print(json.dumps(r,sort_keys=True))
if __name__=="__main__":main()
