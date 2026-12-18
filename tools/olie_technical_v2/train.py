"""Bounded local NF4 QLoRA, no production promotion and no generated-code execution."""
import argparse,contextlib,datetime as dt,json,math,os,pathlib,platform,shutil,subprocess,sys,time
from curriculum import rows,audit,score,verdict
REV="83c0546c452cd88e9908dcfa0968418d5e3da467"
def gpu():
    line=subprocess.check_output(["nvidia-smi","--query-gpu=temperature.gpu,memory.free,utilization.gpu","--format=csv,noheader,nounits"],text=True,timeout=8).splitlines()[0]
    return tuple(map(int,line.split(",")))
def gate(root,start,initial=False):
    if time.monotonic()-start>420:raise RuntimeError("deadline")
    if shutil.disk_usage(root).free<40*1024**3:raise RuntimeError("disk reserve")
    t,free,util=gpu()
    if t>=75 or free<(3500 if initial else 600) or (initial and util>25):raise RuntimeError("GPU gate")
@contextlib.contextmanager
def lock(path):
    if not path.is_file() or path.is_symlink():raise RuntimeError("shared XLD lock required")
    with path.open("r+b") as f:
        if os.name=="nt":
            import msvcrt
            msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        try:yield
        finally:
            f.seek(0)
            if os.name=="nt":msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
            else:fcntl.flock(f,fcntl.LOCK_UN)
def run(root,state):
    start=time.monotonic()
    if platform.system() not in ("Windows","Linux"):raise RuntimeError("dedicated compute only")
    if os.name=="nt" and root.drive.upper()!="E:":raise RuntimeError("Windows E: required")
    model=root/"hf"/"hub"/"models--Qwen--Qwen2.5-Coder-1.5B-Instruct"/"snapshots"/REV
    if (model/"model.safetensors").stat().st_size!=3087467144:raise RuntimeError("pinned weights absent")
    with lock(root/"xld"/"worker.lock"):
        gate(root,start,True)
        day=dt.datetime.now(dt.timezone.utc).date().isoformat()
        state.mkdir(exist_ok=True,parents=True)
        dest=state/day
        dest.mkdir() # one attempt per UTC day, including failures; never overwrite
        try:
            os.environ.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",HF_HUB_DISABLE_TELEMETRY="1")
            import torch
            from transformers import AutoModelForCausalLM,AutoTokenizer,BitsAndBytesConfig
            from peft import get_peft_model,prepare_model_for_kbit_training,LoraConfig,PeftModel
            if not torch.cuda.is_available():raise RuntimeError("CUDA unavailable")
            torch.manual_seed(261218);torch.set_num_threads(2);torch.cuda.set_per_process_memory_fraction(.70)
            data=rows();fingerprint=audit(data);train=[r for r in data if r["split"]=="train"];hold=[r for r in data if r["split"]!="train"]
            tok=AutoTokenizer.from_pretrained(model,local_files_only=True,trust_remote_code=False)
            m=AutoModelForCausalLM.from_pretrained(model,local_files_only=True,trust_remote_code=False,use_safetensors=True,quantization_config=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type="nf4",bnb_4bit_use_double_quant=True,bnb_4bit_compute_dtype=torch.float16),device_map={"":0},torch_dtype=torch.float16)
            m=prepare_model_for_kbit_training(m,use_gradient_checkpointing=False)
            # Load only prior proven experimental adapters from this local ledger.
            prior=None
            for p in sorted(state.glob("????-??-??/report.json"),reverse=True):
                if p.parent==dest:continue
                try:
                    r=json.loads(p.read_text())
                    if r.get("accepted_experimental") is True and r.get("dataset_sha256")==fingerprint and (p.parent/"adapter"/"adapter_model.safetensors").is_file():prior=p.parent/"adapter";break
                except (OSError,ValueError):continue
            if prior:m=PeftModel.from_pretrained(m,prior,is_trainable=True)
            else:m=get_peft_model(m,LoraConfig(r=4,lora_alpha=8,lora_dropout=0.,target_modules=["q_proj","v_proj"],task_type="CAUSAL_LM"))
            def ids(q):return tok.apply_chat_template([{"role":"user","content":q}],tokenize=True,add_generation_prompt=True,return_tensors="pt").to("cuda")
            def evaluate():
                m.eval();m.config.use_cache=True
                output=[]
                with torch.inference_mode():
                    for r in hold:
                        gate(root,start)
                        token=ids(r["prompt"])
                        res=m.generate(token,attention_mask=torch.ones_like(token),do_sample=False,max_new_tokens=8,pad_token_id=tok.eos_token_id)
                        output.append(tok.decode(res[0,token.shape[1]:],skip_special_tokens=True))
                return score(hold,output)
            base=evaluate();print("baseline",sum(base),"/",len(hold),flush=True)
            m.train();m.config.use_cache=False
            params=[p for p in m.parameters() if p.requires_grad]
            opt=torch.optim.AdamW(params,lr=1e-4);losses=[]
            torch.cuda.reset_peak_memory_stats()
            for i,r in enumerate(train):
                gate(root,start);x=ids(r["prompt"]);y=tok(r["answer"]+tok.eos_token,add_special_tokens=False,return_tensors="pt").input_ids.cuda()
                joined=torch.cat([x,y],dim=1);labels=joined.clone();labels[:,:x.shape[1]]=-100
                opt.zero_grad(set_to_none=True);loss=m(input_ids=joined,labels=labels).loss
                if not math.isfinite(loss.item()):raise RuntimeError("nonfinite loss")
                loss.backward();torch.nn.utils.clip_grad_norm_(params,1.);opt.step();losses.append(float(loss.item()))
                if (i+1)%10==0:print("step",i+1,flush=True)
            candidate=evaluate();report=verdict(hold,base,candidate)
            gate(root,start)
            if report["accepted_experimental"]:m.save_pretrained(dest/"adapter",safe_serialization=True)
            report.update(model="Qwen2.5-Coder-1.5B-Instruct",revision=REV,dataset_sha256=fingerprint,observed_at=dt.datetime.now(dt.timezone.utc).isoformat(),train=len(train),validation=15,test=15,baseline_total=sum(base),candidate_total=sum(candidate),adapter_saved=report["accepted_experimental"],prior_experimental=prior is not None,peak_bytes=torch.cuda.max_memory_allocated(),seconds=round(time.monotonic()-start,2),first_loss=losses[0],last_loss=losses[-1])
            (dest/"report.json").write_text(json.dumps(report,indent=2));print("REPORT "+json.dumps(report),flush=True)
        except Exception as e:
            (dest/"failure.json").write_text(json.dumps({"status":"failed","error":type(e).__name__}))
            raise
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--root",type=pathlib.Path,required=True);a=p.parse_args()
    run(a.root.resolve(),a.root.resolve()/"olie-technical-v2"/"runs")
