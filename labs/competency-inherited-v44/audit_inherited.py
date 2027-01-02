"""Inherited-adapter comparison. Run from a new isolated evidence directory.

Uses existing v44 generator, C reference, worker lock and resource gates.
No downloads, training, production routing or adapter mutation.
"""
import argparse,contextlib,datetime,gc,hashlib,json,math,os,random,statistics,sys,time
from pathlib import Path
from lineage import verify,sha

def read(p):return json.loads(Path(p).read_bytes())
def digest(o):return hashlib.sha256(json.dumps(o,sort_keys=True).encode()).hexdigest()
def save(p,o):
    with p.open("x",encoding="utf-8") as f:json.dump(o,f,indent=2,sort_keys=True);f.flush();os.fsync(f.fileno())
def rows_of(batch):return [r for s in ("train","validation","test") for r in batch[s]]

def prepare(root,here,child,expected,new_seed,prior_seeds):
    from independent_eval44 import REV,verified_batch,cur,make_holdout,operand_key,reference,sample
    from verify_trace44 import question
    lab=root/"oracle-fusion/evolution-lab";runs=root/"olie-specialist-c68k-arm64-v1/runs"
    previous=read(root/"oracle-fusion/fusion20-eval44/result.json")
    line=verify(runs,child,expected,REV,previous)
    p=read(runs/line["parent"]/"report.json");c=read(runs/child/"report.json")
    pb,cb=verified_batch(p,cur.batch),verified_batch(c,cur.batch)
    actual=rows_of(pb)+rows_of(cb);keys={operand_key(r) for r in actual}
    if None in keys:raise ValueError("unrecognized lineage operand")
    if len(actual)!=200:raise ValueError("unexpected lineage batch size")
    # Reconstruct and verify the previously evaluated parent holdout EXACTLY.
    old,old_cases=sample(p)
    if digest(old)!=previous["holdout_sha256"]:raise ValueError("prior holdout hash mismatch")
    p_rows=rows_of(pb)
    old_a,_=make_holdout(p_rows)
    old_b,_=make_holdout(p_rows+old_a,seed=prior_seeds[0])
    old_c,_=make_holdout(p_rows+old_a+old_b,seed=prior_seeds[1])
    practice=[]
    for domain in ("m68k","arm64"):
        pack=read(lab/(domain+"-practice.json"))
        if pack.get("practice_only") is not True:raise ValueError("practice scope")
        practice.extend(pack["rows"])
    practice_keys={k for r in practice if (k:=operand_key(r)) is not None}
    # All actual lineage train/validation/test data plus known previous
    # evaluation pools and practice keys are excluded from the new holdout.
    exclude=keys | practice_keys | {operand_key(r) for r in old_a+old_b+old_c}
    exact={r["prompt"] for r in actual+practice+old_a+old_b+old_c}
    generated_keys=set();generated_exact=set()
    for shard in range(300):
        _,batch=cur.batch(c["curriculum_generation"],shard,"m68k")
        for r in rows_of(batch):
            generated_exact.add(r["prompt"]);generated_keys.add(operand_key(r))
    if None in generated_keys:raise ValueError("unrecognized generated v44 bank")
    # Full generated bank may exhaust small semantic families. Exclude all
    # exact prompts, measure projected overlap separately; distinguish
    # potential future exposure from actual verified adapter lineage.
    exact |= generated_exact
    bankfiles=[]
    for file in sorted((runs.parent/"curriculum42").glob("bank-*.jsonl")):
        raw=file.read_bytes();bankfiles.append(dict(name=file.name,sha256=hashlib.sha256(raw).hexdigest()))
        for rawline in raw.splitlines():
            r=json.loads(rawline)
            if r.get("domain")=="m68k":exact.add(r["prompt"])
    # Previous 20-model holdout retained only where no verified lineage or
    # practice operand overlaps; never resample it based on model outputs.
    regression=[];reg_cases=[]
    for r,case in zip(old,old_cases):
        if operand_key(r) not in keys|practice_keys:
            regression.append(r);reg_cases.append(case)
    if len(regression)<10:raise ValueError("insufficient uncontaminated prior regression cases")
    rng=random.Random(new_seed);novel=[];novel_cases=[];seen=set(exclude)
    for op in range(10):
        count=0
        for _ in range(4000):
            x,y=rng.getrandbits(32),rng.getrandbits(32)
            item=question(op,x,y);key=operand_key(item)
            if key is None:raise ValueError("unrecognized fresh operand")
            if key in seen or item["prompt"] in exact:continue
            seen.add(key);novel.append(item);novel_cases.append((op,x,y));count+=1
            if count==2:break
        if count!=2:raise ValueError("insufficient disjoint competence cases")
    cases=novel_cases+reg_cases;rows=novel+regression
    if len({operand_key(r) for r in rows})!=len(rows):raise ValueError("evaluation collision")
    if {operand_key(r) for r in novel}&exclude:raise ValueError("fresh projection collision")
    if [r["answer"] for r in rows]!=reference(cases):raise ValueError("C reference mismatch")
    obj=dict(scope="evaluation_only",admitted=False,lineage=line,novel=novel,regression=regression,
             novel_cases=novel_cases,regression_cases=reg_cases,novel_sha256=digest(novel),
             regression_sha256=digest(regression),previous_holdout_sha256=digest(old),
             lineage_rows=len(actual),lineage_unique_keys=len(keys),practice_rows=len(practice),
             practice_recognized=sum(operand_key(r) is not None for r in practice),
             previous_pool_rows=len(old_a)+len(old_b)+len(old_c),full_v44_exact_rows=len(generated_exact),
             full_v44_novel_projected_hits=sum(operand_key(r) in generated_keys for r in novel),
             full_v44_novel_exact_hits=sum(r["prompt"] in generated_exact for r in novel),
             v42_banks=bankfiles,old_regression_kept=len(regression),old_regression_excluded=len(old)-len(regression),
             c_reference=len(rows),training=False,promoted=False)
    save(here/"evaluation-only.json",obj)
    print(json.dumps({k:v for k,v in obj.items() if k not in ("novel","regression","novel_cases","regression_cases")}),flush=True)

def evaluate(root,here,child,expected,wait,*,verify_fn=verify,previous_report=None,family_ids=tuple(range(10)),review_question=None,preload_check=None):
    from independent_eval44 import (REV,admission,priority,worker,gate,gpu,interactive_busy,Deferred,
                                     pad_rows,aggregate,flags)
    from oracle_routing_v1 import bridge
    frozen=read(here/"evaluation-only.json");line=frozen["lineage"]
    runs=root/"olie-specialist-c68k-arm64-v1/runs"
    prev=read(previous_report or root/"oracle-fusion/fusion20-eval44/result.json")
    if verify_fn(runs,child,expected,REV,prev)!=line:raise ValueError("lineage changed since freeze")
    novel=frozen["novel"];regression=frozen["regression"]
    if frozen.get("admitted") is not False or digest(novel)!=frozen["novel_sha256"] or digest(regression)!=frozen["regression_sha256"]:
        raise ValueError("frozen holdout changed")
    for p in here.glob("result-*.json"):
        if read(p).get("status")=="evaluated":raise ValueError("already evaluated")
    evidence=dict(scope="parent vs inherited child, same frozen rows, model only",lineage=line,
                  novel_sha256=frozen["novel_sha256"],regression_sha256=frozen["regression_sha256"],
                  training=False,promoted=False,production_changed=False)
    prior=bridge.ask(None,None,review_question or "/project RetroShopPT/ORACLE-MATRIX-GRID@c4c50e1c58af3ae3233a08b1ff601753e3463c3d Exact route native baseline deferred")
    evidence["oracle_prior"]=dict(status=prior["status"],route=prior["route"],weight_learning=False)
    rows=novel+regression;cases=frozen["novel_cases"]+frozen["regression_cases"]
    os.environ.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",HF_HUB_DISABLE_TELEMETRY="1")
    try:
        worker.guard()
        with admission(root,wait) as (info,began):
            evidence["admission"]=info
            if preload_check is not None:preload_check(root)
            import torch
            from transformers import AutoModelForCausalLM,AutoTokenizer,BitsAndBytesConfig
            from peft import PeftModel,prepare_model_for_kbit_training
            if not torch.cuda.is_available():raise Deferred("cuda_unavailable")
            def check():
                priority(root)
                if time.monotonic()-began>100:raise Deferred("evaluation_budget")
                if interactive_busy(root):raise Deferred("interactive_telemetry_busy")
                temp,free,_=gpu()
                if temp>=70 or free<600:raise Deferred("evaluation_resource_gate")
                gate(root,began)
            torch.manual_seed(261219);torch.set_num_threads(4);torch.cuda.set_per_process_memory_fraction(.80)
            model=root/"hf/hub/models--Qwen--Qwen2.5-Coder-1.5B-Instruct/snapshots"/REV
            if (model/"model.safetensors").stat().st_size!=3087467144:raise Deferred("base_model_unavailable")
            check();t0=time.monotonic()
            tok=AutoTokenizer.from_pretrained(model,local_files_only=True,trust_remote_code=False)
            m=None
            try:
                m=AutoModelForCausalLM.from_pretrained(model,local_files_only=True,trust_remote_code=False,use_safetensors=True,
                    quantization_config=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type="nf4",bnb_4bit_use_double_quant=True,bnb_4bit_compute_dtype=torch.float16),device_map={"":0},dtype=torch.float16)
                m=prepare_model_for_kbit_training(m,use_gradient_checkpointing=False)
                m=PeftModel.from_pretrained(m,runs/line["parent"]/"adapter",adapter_name="parent",is_trainable=False,local_files_only=True)
                m.load_adapter(runs/child/"adapter",adapter_name="child",is_trainable=False,local_files_only=True)
                m.eval();m.config.use_cache=True;load_s=time.monotonic()-t0;check()
                pad=tok.pad_token_id if tok.pad_token_id is not None else tok.eos_token_id
                prompts=[tok.apply_chat_template([{"role":"system","content":"Solve the trace. Output only an unsigned decimal integer."},
                  {"role":"user","content":r["prompt"]}],tokenize=True,add_generation_prompt=True,return_tensors="pt")[0].tolist() for r in rows]
                decoded={"parent":[],"child":[]};seconds={"parent":[],"child":[]}
                free,_=torch.cuda.mem_get_info();size=4 if free>=3*1024**3 else 2 if free>=2*1024**3 else 1
                torch.cuda.reset_peak_memory_stats()
                with torch.inference_mode():
                    for offset in range(0,len(rows),size):
                        p,mask,_=pad_rows(prompts[offset:offset+size],pad,left=True)
                        x=torch.tensor(p,device="cuda");attention=torch.tensor(mask,device="cuda")
                        order=("parent","child") if (offset//size)%2==0 else ("child","parent")
                        for name in order:
                            check();m.set_adapter(name)
                            for param in m.parameters():param.requires_grad_(False)
                            if m.active_adapter!=name:raise ValueError("wrong active adapter")
                            t=time.monotonic();z=m.generate(x,attention_mask=attention,do_sample=False,max_new_tokens=16,pad_token_id=pad)
                            decoded[name].extend(tok.batch_decode(z[:,x.shape[1]:],skip_special_tokens=True))
                            seconds[name].append(time.monotonic()-t);del z
                        del x,attention
                check()
                cut=len(novel)
                def section(start,end):
                    group=rows[start:end];a=decoded["parent"][start:end];b=decoded["child"][start:end]
                    report=aggregate(group,a,b);x=flags(group,a)["semantic"];y=flags(group,b)["semantic"]
                    report["families"]={str(op):dict(total=sum(cases[i][0]==op for i in range(start,end)),
                        parent=sum(x[i-start] for i in range(start,end) if cases[i][0]==op),
                        child=sum(y[i-start] for i in range(start,end) if cases[i][0]==op)) for op in family_ids}
                    return report
                evidence.update(status="evaluated",novel=section(0,cut),regression=section(cut,len(rows)),
                    generation_seconds={k:round(sum(v),3) for k,v in seconds.items()},
                    batch_p50_seconds={k:round(statistics.median(v),3) for k,v in seconds.items()},
                    batch_p95_seconds={k:round(sorted(v)[math.ceil(.95*len(v))-1],3) for k,v in seconds.items()},
                    batch_size=size,load_seconds=round(load_s,3),peak_bytes=torch.cuda.max_memory_allocated())
            finally:
                if m is not None:del m
                gc.collect();torch.cuda.empty_cache()
    except Deferred as e:evidence.update(status="deferred",reason=str(e))
    except (OSError,ValueError,RuntimeError) as e:evidence.update(status="blocked",reason=type(e).__name__)
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    save(here/("result-"+stamp+".json"),evidence)
    print(json.dumps(evidence),flush=True)

if __name__=="__main__":
    a=argparse.ArgumentParser()
    a.add_argument("root",type=Path);a.add_argument("stage",type=Path);a.add_argument("child");a.add_argument("expected");a.add_argument("mode",choices=("prepare","evaluate"))
    a.add_argument("--wait",type=int,choices=(0,30,60,90),default=30)
    a.add_argument("--seed",type=int,help="private locally chosen fresh holdout seed")
    a.add_argument("--prior-seeds",type=int,nargs=2,help="local previous pool seeds")
    p=a.parse_args();root=p.root.resolve();here=p.stage.resolve()
    sys.path.insert(0,str(root/"oracle-fusion/fusion20-eval44"))
    sys.path.insert(0,str(root/"oracle-fusion"))
    assert __debug__
    if p.mode=="prepare":
        if p.seed is None or p.prior_seeds is None:a.error("prepare requires private local seeds")
        prepare(root,here,p.child,p.expected,p.seed,p.prior_seeds)
    else:evaluate(root,here,p.child,p.expected,p.wait)

