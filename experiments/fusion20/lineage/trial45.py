"""Execute one frozen ARM64 group experiment, only under the existing XLD lock.

No live worker changes. Test evaluation is gated and journalled once; no
replay of a started trial. The local protocol/manifest hashes are arguments,
not embedded configuration or published data.
"""
import argparse
import contextlib
import gc
import hashlib
import json
import math
import os
import re
import sys
import time
from pathlib import Path
from collections import Counter

HERE=Path(__file__).resolve().parent
class Deferred(RuntimeError):pass

def sha(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):h.update(chunk)
    return h.hexdigest()

def verified_json(path,want):
    raw=Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=want:raise ValueError("fingerprint mismatch")
    return json.loads(raw)

def initial_config(root,pack,protocol,protocol_sha):
    p=verified_json(protocol,protocol_sha)
    m=verified_json(pack/"manifest.json",p["manifest_sha256"])
    if p["status"]!="preregistered_not_executed" or p["schema"]!=1 or m["schema"]!=1:
        raise ValueError("invalid preregistration")
    if p["base"]["model"]!="Qwen2.5-Coder-1.5B-Instruct" or p["base"]["adapter_parent"] is not None or not p["base"]["local_files_only"] or p["base"]["trust_remote_code"] or not re.fullmatch(r"[a-f0-9]{40}",p["base"]["revision"]):
        raise ValueError("base configuration")
    if p["base"]["quantization"]!="NF4 double quantization float16 compute":raise ValueError("quantization")
    t=p["train"];e=p["evaluation"];a=e["acceptance"]
    if (t["file"],t["rows"],t["epochs"],t["batch_size"],t["optimizer"],t["learning_rate"],t["gradient_clip"],t["seed"],t["optimizer_updates"],t["loss"])!=("train.jsonl",84,1,2,"AdamW defaults except lr",.00005,1,261219,42,"mask prompt; supervise answer plus EOS"):
        raise ValueError("train protocol")
    if t["lora"]!={"r":4,"alpha":8,"dropout":0,"targets":["q_proj","v_proj"]}:
        raise ValueError("lora protocol")
    if (e["system_prompt"],e["generation"],e["validation_rows"],e["test_rows"],e["same_tokenizer_and_padding"],e["base_adapter_disabled"])!=("Solve the trace. Output only an unsigned decimal integer.",{"do_sample":False,"max_new_tokens":16,"batch_size":4},28,28,True,True):
        raise ValueError("evaluation protocol")
    if (a["validation_min_new_correct"],a["validation_regressions_max"],a["test_min_new_correct"],a["test_regressions_max"],a["never_promote"])!=(2,0,2,0,True):
        raise ValueError("acceptance gate")
    if m["counts"]!={"train":84,"validation":28,"test":28} or not m["protocol"]["fresh_adapter_required"] or not m["protocol"]["test_once_after_configuration_frozen"]:
        raise ValueError("manifest policy")
    if sha(HERE/"group45.py")!=m["generator_sha256"] or sha(HERE/"reference_group45.c")!=m["reference_sha256"]:
        raise ValueError("generator changed")
    for name,file in (("ancestral_overlap",HERE/"ancestral_overlap.py"),("adapter_lineage",HERE/"adapter_lineage.py"),
                      ("operand_overlap",root/"oracle-fusion"/"evolution-lab"/"operand_overlap.py")):
        if sha(file)!=p["dependency_sha256"][name]:raise ValueError("audit dependency changed")
    # Integrity bytes only. Do not parse test rows or tokenize them here.
    for s in ("train","validation","test"):
        if sha(pack/(s+".jsonl"))!=m["split_sha256"][s]:raise ValueError("split changed")
    return p,m

def load_split(pack,manifest,s):
    raw=(pack/(s+".jsonl")).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=manifest["split_sha256"][s]:raise ValueError("split changed")
    rows=[json.loads(line) for line in raw.splitlines()]
    if len(rows)!=manifest["counts"][s] or len({r["id"] for r in rows})!=len(rows):
        raise ValueError("split rows")
    if any(not isinstance(r["prompt"],str) or not re.fullmatch(r"[0-9]{1,10}",str(r["answer"])) or r["family"] not in ("select","execute") for r in rows):
        raise ValueError("split row shape")
    return rows

def score(rows,base,candidate,parse):
    if not len(rows)==len(base)==len(candidate):raise ValueError("output count")
    result={"total":len(rows),"baseline":0,"candidate":0,"gains":0,"regressions":0,"exact_before":0,"exact_after":0,"by_family":{},
            "baseline_diagnostics":{},"candidate_diagnostics":{}}
    def kind(text,want):
        a=parse(text)
        if a==int(want):return "correct"
        if not isinstance(text,str) or not text.strip():return "empty_or_nontext"
        if a is not None:return "wrong_numeric"
        return "invalid_format"
    for r,b,c in zip(rows,base,candidate):
        want=str(r["answer"]);x,y=parse(b)==int(want),parse(c)==int(want)
        family=result["by_family"].setdefault(r["family"],{"total":0,"baseline":0,"candidate":0,"gains":0,"regressions":0})
        family["total"]+=1
        for key,val in (("baseline",x),("candidate",y),("gains",not x and y),("regressions",x and not y)):
            result[key]+=int(val);family[key]+=int(val)
        result["exact_before"]+=int(isinstance(b,str) and b.strip()==want)
        result["exact_after"]+=int(isinstance(c,str) and c.strip()==want)
        for key,output in (("baseline_diagnostics",b),("candidate_diagnostics",c)):
            k=kind(output,want);result[key][k]=result[key].get(k,0)+1
    return result

def qualifies(s):
    return s["gains"]>=2 and s["regressions"]==0

class Journal:
    def __init__(self,out,initial):
        self.out=Path(out)
        self.out.mkdir(parents=False,exist_ok=False)
        self.row=dict(initial,status="started",training=False,promoted=False,test_opened=False,optimizer_updates=0)
        self.update()
    def update(self,**changes):
        self.row.update(changes)
        p=self.out/"result.json";tmp=p.with_suffix(".tmp")
        with tmp.open("w",encoding="utf-8") as f:
            json.dump(self.row,f,sort_keys=True);f.flush();os.fsync(f.fileno())
        os.replace(tmp,p)
    def test_once(self):
        if self.row["test_opened"]:raise ValueError("test already opened")
        self.update(test_opened=True,status="test_started")

def workflow(engine,read,journal,parse):
    # Test rows not requested until the immutable candidate passes validation.
    train=read("train");val=read("validation")
    journal.update(status="baseline_validation")
    baseline,base_s=engine.evaluate(val,base=True)
    bscore=score(val,baseline,baseline,parse)
    journal.update(baseline_validation={"correct":bscore["baseline"],"total":bscore["total"],
                  "by_family":{k:{"correct":v["baseline"],"total":v["total"]} for k,v in bscore["by_family"].items()},
                  "diagnostics":bscore["baseline_diagnostics"],"generation_seconds":base_s},
                  status="training",training_started=True)
    training=engine.train(train,journal)
    if training["optimizer_updates"]!=42:raise ValueError("partial training")
    journal.update(training=True,training_metrics=training,status="candidate_validation")
    after,after_s=engine.evaluate(val,base=False)
    metrics=score(val,baseline,after,parse)
    journal.update(validation=metrics,validation_generation_seconds={"baseline":base_s,"candidate":after_s},
                   validation_gate=qualifies(metrics))
    if not qualifies(metrics):
        journal.update(status="rejected_validation",test_evaluated=False,accepted_experimental=False)
        return
    frozen=engine.freeze()
    journal.update(frozen_artifacts=frozen,status="candidate_frozen")
    journal.test_once()
    test=read("test")
    before,after,seconds=engine.paired(test)
    result=score(test,before,after,parse)
    journal.update(status="evaluated_test",test_evaluated=True,test=result,test_generation_seconds=seconds,
                   accepted_experimental=qualifies(result))

class Runtime:
    def __init__(self,root):
        self.root=root
        sys.path[:0]=[str(root/"olie-technical-v21"),str(root/"xld")]
        from guard import REV,lock,gate,gpu
        from oracle_priority import training_blocked
        from interactive_guard import interactive_busy
        from oracle_batching import pad_rows
        from curriculum import parse_answer
        self.rev=REV;self.lock=lock;self.gate=gate;self.gpu=gpu;self.training_blocked=training_blocked
        self.interactive_busy=interactive_busy;self.pad_rows=pad_rows;self.parse=parse_answer
        self.last_sample=None
    def priority(self):
        root=self.root
        if any((p/"PAUSE").exists() for p in (root,root/"olie53",root/"olie-technical-v21",
          root/"olie-specialist-c68k-arm64-v1",root/"oracle-fusion"/"evolution-lab",HERE)) or self.training_blocked(root):
            raise Deferred("pause_or_interactive_priority")
    @contextlib.contextmanager
    def admission(self,wait):
        start=time.monotonic();attempts=0
        with contextlib.ExitStack() as stack:
            while True:
                self.priority();attempts+=1
                try:
                    stack.enter_context(self.lock(self.root/"xld"/"worker.lock"))
                    break
                except OSError:
                    remaining=wait-(time.monotonic()-start)
                    if remaining<=0:raise Deferred("worker_lock_timeout")
                    time.sleep(min(.75,remaining))
            self.priority()
            began=time.monotonic()
            try:self.gate(self.root,began,True)
            except (OSError,ValueError,RuntimeError) as e:raise Deferred("initial_resource_gate") from e
            yield {"attempts":attempts,"wait_seconds":round(began-start,3)},began
    def check(self,began):
        self.priority()
        if time.monotonic()-began>210:raise Deferred("trial_budget")
        if self.interactive_busy(self.root):raise Deferred("interactive_telemetry_busy")
        try:
            temp,free,util=self.gpu()
            self.last_sample={"temperature_c":temp,"free_vram_mib":free,"utilization_pct":util}
            if temp>=70:raise Deferred("gpu_temperature_limit")
            if free<600:raise Deferred("gpu_vram_reserve")
            self.gate(self.root,began)
        except Deferred:raise
        except (OSError,ValueError,RuntimeError) as e:raise Deferred("shared_gate_rejected") from e

class LocalEngine:
    def __init__(self,runtime,began,protocol,out):
        self.rt=runtime;self.began=began;self.p=protocol;self.out=out
        self.m=None
        os.environ.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",HF_HUB_DISABLE_TELEMETRY="1")
        import torch
        from transformers import AutoModelForCausalLM,AutoTokenizer,BitsAndBytesConfig
        from peft import get_peft_model,prepare_model_for_kbit_training,LoraConfig
        self.torch=torch
        if not torch.cuda.is_available():raise Deferred("cuda_unavailable")
        if protocol["base"]["revision"]!=runtime.rev:raise ValueError("revision changed")
        model=runtime.root/"hf"/"hub"/"models--Qwen--Qwen2.5-Coder-1.5B-Instruct"/"snapshots"/runtime.rev
        if (model/"model.safetensors").stat().st_size!=3087467144:raise Deferred("base_model_unavailable")
        torch.manual_seed(261219);torch.set_num_threads(4);torch.cuda.set_per_process_memory_fraction(.80)
        runtime.check(began);t0=time.monotonic()
        try:
            self.tok=AutoTokenizer.from_pretrained(model,local_files_only=True,trust_remote_code=False)
            self.m=AutoModelForCausalLM.from_pretrained(model,local_files_only=True,trust_remote_code=False,use_safetensors=True,
                quantization_config=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type="nf4",bnb_4bit_use_double_quant=True,bnb_4bit_compute_dtype=torch.float16),device_map={"":0},dtype=torch.float16)
            self.m=prepare_model_for_kbit_training(self.m,use_gradient_checkpointing=False)
            self.m=get_peft_model(self.m,LoraConfig(r=4,lora_alpha=8,lora_dropout=0.,target_modules=["q_proj","v_proj"],task_type="CAUSAL_LM"))
            self.pad=self.tok.pad_token_id if self.tok.pad_token_id is not None else self.tok.eos_token_id
            self.load_seconds=round(time.monotonic()-t0,3)
            runtime.check(began)
            if torch.cuda.mem_get_info()[0]<3*1024**3:raise Deferred("fixed_batch_resource_gate")
            torch.cuda.reset_peak_memory_stats()
        except BaseException:
            self.close()
            raise
    def check(self):self.rt.check(self.began)
    def ids(self,q):
        return self.tok.apply_chat_template([{"role":"system","content":self.p["evaluation"]["system_prompt"]},
                {"role":"user","content":q}],tokenize=True,add_generation_prompt=True,return_tensors="pt")[0].tolist()
    def batch_generate(self,rows,base):
        self.check()
        torch=self.torch
        prompts=[self.ids(r["prompt"]) for r in rows]
        p,mask,_=self.rt.pad_rows(prompts,self.pad,left=True)
        x=torch.tensor(p,device="cuda");attention=torch.tensor(mask,device="cuda")
        start=time.monotonic()
        with torch.inference_mode():
            cm=self.m.disable_adapter() if base else contextlib.nullcontext()
            with cm:
                z=self.m.generate(x,attention_mask=attention,do_sample=False,max_new_tokens=16,pad_token_id=self.pad)
                outputs=self.tok.batch_decode(z[:,x.shape[1]:],skip_special_tokens=True)
        return outputs,time.monotonic()-start
    def evaluate(self,rows,base):
        self.m.eval();self.m.config.use_cache=True
        outputs=[];seconds=0.0
        for i in range(0,len(rows),4):
            got,s=self.batch_generate(rows[i:i+4],base);outputs.extend(got);seconds+=s
        return outputs,round(seconds,3)
    def train(self,rows,journal):
        torch=self.torch;self.check()
        if torch.cuda.mem_get_info()[0]<2*1024**3:raise Deferred("fixed_train_batch_resource_gate")
        self.m.train();self.m.config.use_cache=False
        params=[p for p in self.m.parameters() if p.requires_grad]
        opt=torch.optim.AdamW(params,lr=.00005)
        prompts=[self.ids(r["prompt"]) for r in rows]
        targets=[self.tok(r["answer"]+self.tok.eos_token,add_special_tokens=False,return_tensors="pt").input_ids[0].tolist() for r in rows]
        start=time.monotonic();losses=[]
        for i in range(0,len(rows),2):
            self.check()
            seqs=[a+b for a,b in zip(prompts[i:i+2],targets[i:i+2])]
            labels=[[-100]*len(a)+b for a,b in zip(prompts[i:i+2],targets[i:i+2])]
            p,mask,labs=self.rt.pad_rows(seqs,self.pad,labels=labels)
            x=torch.tensor(p,device="cuda");att=torch.tensor(mask,device="cuda");lab=torch.tensor(labs,device="cuda")
            opt.zero_grad(set_to_none=True)
            loss=self.m(input_ids=x,attention_mask=att,labels=lab).loss
            value=loss.item()
            if not math.isfinite(value):raise RuntimeError("nonfinite loss")
            loss.backward();torch.nn.utils.clip_grad_norm_(params,1.);opt.step()
            losses.append(value)
            journal.update(optimizer_updates=len(losses))
            del loss,x,att,lab
        del opt
        return {"optimizer_updates":len(losses),"train_seconds":round(time.monotonic()-start,3),"mean_loss":round(sum(losses)/len(losses),6)}
    def freeze(self):
        self.check()
        adapter=self.out/"experimental_adapter"
        if adapter.exists():raise ValueError("adapter exists")
        self.m.save_pretrained(adapter,safe_serialization=True)
        self.m.requires_grad_(False)
        return {name:sha(adapter/name) for name in ("adapter_model.safetensors","adapter_config.json")}
    def paired(self,rows):
        self.m.eval();self.m.config.use_cache=True
        result={"baseline":[],"candidate":[]};seconds={"baseline":0.0,"candidate":0.0}
        for i in range(0,len(rows),4):
            order=("baseline","candidate") if (i//4)%2==0 else ("candidate","baseline")
            for name in order:
                got,s=self.batch_generate(rows[i:i+4],name=="baseline")
                result[name].extend(got);seconds[name]+=s
        self.check()
        return result["baseline"],result["candidate"],{k:round(v,3) for k,v in seconds.items()}
    def close(self):
        self.m=None;gc.collect()
        if self.torch.cuda.is_available():self.torch.cuda.empty_cache()

def run(root,pack,protocol,protocol_sha,out,wait):
    if not __debug__:raise RuntimeError("assertions required")
    if out.exists():raise ValueError("trial already exists; no replay")
    p,m=initial_config(root,pack,protocol,protocol_sha)
    rt=Runtime(root)
    evidence={"manifest_sha256":p["manifest_sha256"],"protocol_sha256":protocol_sha,
              "fresh_adapter":True,"promoted":False,"practice_archived":False,"training":False}
    try:
        with rt.admission(wait) as (info,began):
            if out.exists():raise ValueError("trial already exists; no replay")
            evidence["admission"]=info
            journal=Journal(out,evidence);engine=None
            try:
                engine=LocalEngine(rt,began,p,out)
                journal.update(load_seconds=engine.load_seconds)
                workflow(engine,lambda s:load_split(pack,m,s),journal,rt.parse)
                journal.update(total_seconds=round(time.monotonic()-began,3),peak_bytes=engine.torch.cuda.max_memory_allocated())
            except Deferred as e:
                journal.update(status="interrupted_resource",reason=str(e),accepted_experimental=False,
                               resource_sample=rt.last_sample,partial_training=0<journal.row["optimizer_updates"]<42,
                               total_seconds=round(time.monotonic()-began,3),
                               peak_bytes=engine.torch.cuda.max_memory_allocated() if engine is not None else None)
            except Exception as e:
                journal.update(status="failed",reason=type(e).__name__,accepted_experimental=False)
                raise
            finally:
                if engine is not None:engine.close()
            return journal.row
    except Deferred as e:
        return dict(evidence,status="deferred",reason=str(e))

if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("root",type=Path);a.add_argument("pack",type=Path);a.add_argument("protocol",type=Path)
    a.add_argument("protocol_sha");a.add_argument("out",type=Path);a.add_argument("--wait",type=float,default=90)
    p=a.parse_args()
    print(json.dumps(run(p.root.resolve(),p.pack.resolve(),p.protocol.resolve(),p.protocol_sha,p.out.resolve(),min(90,max(1,p.wait))),sort_keys=True))
