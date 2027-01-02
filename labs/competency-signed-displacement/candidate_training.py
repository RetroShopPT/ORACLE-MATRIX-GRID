"""Experimental training/evaluation core from the structured M68K pilot.

The caller supplies separately verified splits, exact local model snapshot, and
existing authorized admission/gate functions. The caller MUST acquire and hold
the real worker lease before invoking run. This module is not a coordinator,
does not start training on import, and never modifies active models.
The local provenance and split verification wrapper is kept private.
"""
import contextlib, gc, hashlib, os, random, re, statistics, time
from pathlib import Path
from structured_steps import FIELDS,SYSTEM,score
from signed_displacement import key
from supervision import assistant_labels,pad_training_batch,paired_transitions

def operands(q):
    m=re.fullmatch(r"M68K: PC after fetch=(\d+)\. Add signed 8-bit displacement encoded by low byte of (\d+)\. Wrap to 24 bits\.",q)
    if m is None or key(q) is None:
        raise ValueError("unrecognized prompt")
    return tuple(map(int,m.groups()))

def summarize(rows,outs):
    scored=[score(*operands(r["prompt"]),o) for r,o in zip(rows,outs,strict=True)]
    return dict(total=len(rows),format_ok=sum(r["format_ok"] for r in scored),
        trace_correct=sum(r["trace_correct"] for r in scored),
        final_correct=sum(r["final_correct"] for r in scored),
        fields={f:sum(r["field_correct"][f] for r in scored) for f in FIELDS},
        first_wrong={f:sum(r["first_wrong_field"]==f for r in scored) for f in FIELDS}),scored

def paired(rows,out):
    base,a=summarize(rows,out["baseline"]);cand,b=summarize(rows,out["candidate"])
    return dict(baseline=base,candidate=cand,**paired_transitions(a,b))

def run(train,val,hold,old,began,result,*,root,stage,model,revision,priority,gpu,gate,interactive_busy,pad_rows,aggregate,Deferred):
    os.environ.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",HF_HUB_DISABLE_TELEMETRY="1")
    import torch
    from transformers import AutoModelForCausalLM,AutoTokenizer,BitsAndBytesConfig
    from peft import get_peft_model,LoraConfig,prepare_model_for_kbit_training
    if not torch.cuda.is_available():raise Deferred("cuda_unavailable")
    def check():
        priority(root)
        if time.monotonic()-began>380:raise Deferred("candidate_budget")
        if interactive_busy(root):raise Deferred("interactive_telemetry_busy")
        temp,free,_=gpu()
        if temp>=70 or free<600:raise Deferred("candidate_resource_gate")
        gate(root,began)
    torch.manual_seed(261219);torch.set_num_threads(4);torch.cuda.set_per_process_memory_fraction(.80)
    model=Path(model)
    if revision!="83c0546c452cd88e9908dcfa0968418d5e3da467":raise Deferred("base_revision_mismatch")
    if (model/"model.safetensors").stat().st_size!=3087467144:raise Deferred("base_model_unavailable")
    check();t0=time.monotonic()
    tok=AutoTokenizer.from_pretrained(model,local_files_only=True,trust_remote_code=False)
    m=None;opt=None
    try:
        # Same model/quantization as the validation-only baseline.
        m=AutoModelForCausalLM.from_pretrained(model,local_files_only=True,trust_remote_code=False,use_safetensors=True,
            quantization_config=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type="nf4",bnb_4bit_use_double_quant=True,bnb_4bit_compute_dtype=torch.float16),device_map={"":0},dtype=torch.float16)
        m=prepare_model_for_kbit_training(m,use_gradient_checkpointing=False)
        m=get_peft_model(m,LoraConfig(r=8,lora_alpha=16,lora_dropout=0.0,bias="none",target_modules=["q_proj","v_proj"],task_type="CAUSAL_LM"))
        result["load_seconds"]=round(time.monotonic()-t0,3)
        pad=tok.pad_token_id if tok.pad_token_id is not None else tok.eos_token_id
        sequences=[]
        for row in train:
            msg=row["messages"]
            prefix=tok.apply_chat_template(msg[:2],tokenize=True,add_generation_prompt=True)
            full=tok.apply_chat_template(msg,tokenize=True,add_generation_prompt=False)
            # Refuse tokenizer/template mismatch rather than training on user text.
            sequences.append(assistant_labels(prefix,full))
        params=[p for p in m.parameters() if p.requires_grad]
        assert params and all("lora_" in n for n,p in m.named_parameters() if p.requires_grad)
        result["trainable_parameters"]=sum(p.numel() for p in params)
        result["supervised_tokens"]=sum(sum(x!=-100 for x in y) for _,y in sequences)
        opt=torch.optim.AdamW(params,lr=2e-4,weight_decay=0.0,foreach=False)
        m.train();m.config.use_cache=False
        order=list(range(len(train)));random.Random(261219).shuffle(order)
        ttrain=time.monotonic();losses=[];result["optimizer_updates"]=0
        torch.cuda.reset_peak_memory_stats()
        for off in range(0,len(order),2):
            check()
            batch=[sequences[i] for i in order[off:off+2]]
            padded,attention,labels=pad_training_batch(batch,pad)
            x=torch.tensor(padded,device="cuda")
            mask=torch.tensor(attention,device="cuda")
            y=torch.tensor(labels,device="cuda")
            opt.zero_grad(set_to_none=True)
            loss=m(input_ids=x,attention_mask=mask,labels=y).loss
            if not torch.isfinite(loss).item():raise Deferred("nonfinite_loss")
            loss.backward()
            norm=torch.nn.utils.clip_grad_norm_(params,1.0)
            if not torch.isfinite(norm).item():raise Deferred("nonfinite_gradient")
            check();opt.step()
            losses.append(float(loss.detach()));result["optimizer_updates"]+=1
            del x,mask,y,loss,norm
            if result["optimizer_updates"]%5==0:print("optimizer updates:",result["optimizer_updates"],flush=True)
        opt.zero_grad(set_to_none=True);del opt;opt=None
        result.update(training_seconds=round(time.monotonic()-ttrain,3),
            loss_first=round(losses[0],4),loss_last=round(losses[-1],4),training_peak_bytes=torch.cuda.max_memory_allocated())
        assert result["optimizer_updates"]==15
        m.eval();m.config.use_cache=True
        torch.cuda.empty_cache();check()
        def infer(rows,system,budget):
            d={"baseline":[],"candidate":[]};seconds={"baseline":[],"candidate":[]}
            prm=[tok.apply_chat_template([{"role":"system","content":system},{"role":"user","content":r["prompt"]}],tokenize=True,add_generation_prompt=True) for r in rows]
            free,_=torch.cuda.mem_get_info();size=4 if free>=3*1024**3 else 2 if free>=2*1024**3 else 1
            with torch.inference_mode():
                for off in range(0,len(rows),size):
                    p,mask,_=pad_rows(prm[off:off+size],pad,left=True)
                    x=torch.tensor(p,device="cuda");attention=torch.tensor(mask,device="cuda")
                    for name in (("baseline","candidate") if (off//size)%2==0 else ("candidate","baseline")):
                        check();start=time.monotonic()
                        with (m.disable_adapter() if name=="baseline" else contextlib.nullcontext()):
                            z=m.generate(x,attention_mask=attention,do_sample=False,max_new_tokens=budget,pad_token_id=pad)
                            answers=tok.batch_decode(z[:,x.shape[1]:],skip_special_tokens=True)
                        seconds[name].append(time.monotonic()-start);d[name].extend(answers)
                        del z,answers
                    del x,attention
            return d,dict(batch_size=size,max_new_tokens=budget,generation_seconds={k:round(sum(v),3) for k,v in seconds.items()},batch_p50_seconds={k:round(statistics.median(v),3) for k,v in seconds.items()})
        # Candidate is frozen from here: no tuning using either split.
        for name,rows in (("validation",val),("holdout",hold)):
            d,t=infer(rows,SYSTEM,32)
            result[name]=dict(metrics=paired(rows,d),timing=t)
            print(name,"evaluated",flush=True)
        d,t=infer(old,"Solve the trace. Output only an unsigned decimal integer.",16)
        result["independent_direct_regression"]=dict(metrics=aggregate(old,d["baseline"],d["candidate"]),timing=t)
        check()
        h=result["holdout"]["metrics"];reg=result["independent_direct_regression"]["metrics"]
        # Conservative experimental recommendation only; no automatic promotion.
        improves=h["gains"]["trace_correct"]>=3 and h["regressions"]["trace_correct"]==0 and h["gains"]["final_correct"]>=3 and h["regressions"]["final_correct"]==0 and reg["regressions"]==0
        result["status"]="candidate_for_review" if improves else "rejected"
        result["criterion"]=">=3/20 gains in both complete trace and final result, zero paired regressions in both and zero independent direct regressions; no promotion"
        if improves:
            target=Path(stage)/"candidate-adapter"
            assert not target.exists()
            m.save_pretrained(target,safe_serialization=True)
            result["adapter_saved"]=True
            result["adapter_sha256"]=hashlib.sha256((target/"adapter_model.safetensors").read_bytes()).hexdigest()
        result["peak_bytes"]=torch.cuda.max_memory_allocated()
    finally:
        if opt is not None:del opt
        if m is not None:del m
        gc.collect();torch.cuda.empty_cache()
