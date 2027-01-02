"""Isolated paired prompt evaluation of one M68K competence, immutable evidence.
Usage: python model_eval.py prepare --root ROOT --seed PRIVATE_SEED; then evaluate.
No weight updates, downloads, production routing or private sample publication.
"""
import argparse,datetime,gc,hashlib,json,math,os,random,statistics,subprocess,sys,tempfile,time
from pathlib import Path
from move_byte import solve,key,prompt,DIRECT,diagnostic
from short_tasks import BYTE,CCR,byte_prompt,ccr_prompt,assess
HERE=Path(__file__).parent
def read(p):return json.loads(Path(p).read_bytes())
def digest(o):return hashlib.sha256(json.dumps(o,sort_keys=True).encode()).hexdigest()
def save(p,o):
    with p.open("x",encoding="utf-8") as f:json.dump(o,f,indent=2,sort_keys=True);f.flush();os.fsync(f.fileno())
def init(root):
    sys.path[:0]=[str(root/"oracle-fusion/fusion20-eval44"),str(root/"oracle-fusion"),str(root/"oracle-fusion/evolution-lab/competency-inherited-v44-20261221T20")]
def projected(r,operand_key):
    k=operand_key(r)
    if k and (k[:2]==("m68k","move.b-full") or k[:2]==("arm64","bfi w0,w1,#0,#8")):return tuple(k[2:])
    return None
def prepare(root,seed,pool_seeds,verify_existing=False):
    from independent_eval44 import REV,verified_batch,cur,operand_key,worker
    from lineage import verify
    from verify_trace44 import make_holdout
    lab=root/"oracle-fusion/evolution-lab";runs=root/"olie-specialist-c68k-arm64-v1/runs"
    old=read(lab/"competency-inherited-v44-20261221T20/evaluation-only.json")
    line=old["lineage"]
    prior=read(root/"oracle-fusion/fusion20-eval44/result.json")
    assert verify(runs,line["child"],line["child_report_sha256"],REV,prior)==line
    excluded=set();source_counts={};unknown={}
    def add(name,rows):
        count=0;unk=0
        for r in rows:
            k=operand_key(r)
            if k is None:unk+=1
            q=projected(r,operand_key)
            if q is not None:excluded.add(q);count+=1
        source_counts[name]=count;unknown[name]=unk
    for name in ("parent","child"):
        r=read(runs/line[name]/"report.json")
        b=verified_batch(r,cur.batch);add("lineage_"+name,[v for rows in b.values() for v in rows])
    generation=read(runs/line["child"]/"report.json")["curriculum_generation"]
    for domain in ("m68k","arm64"):
        if domain=="m68k":
            rows=[]
            for shard in range(300):
                _,b=cur.batch(generation,shard,domain);rows.extend(v for split in b.values() for v in split)
            add("generated_v44_"+domain,rows)
        # v44 generator is M68K-only; ARM64 screened in existing v42 files and practice.
        pack=read(lab/(domain+"-practice.json"));assert pack["practice_only"] is True
        add("practice_"+domain,pack["rows"])
    for file in sorted((runs.parent/"curriculum42").glob("bank-*.jsonl")):
        add(file.name,[json.loads(line) for line in file.read_bytes().splitlines()])
    add("previous_novel",old["novel"]);add("previous_regression",old["regression"])
    p=read(runs/line["parent"]/"report.json");b=verified_batch(p,cur.batch)
    actual=[r for rows in b.values() for r in rows]
    a,_=make_holdout(actual,seed=pool_seeds[0]);b,_=make_holdout(actual+a,seed=pool_seeds[1]);c,_=make_holdout(actual+a+b,seed=pool_seeds[2])
    add("previous_pools",a+b+c)
    previous=read(lab/"competency-move-byte-20261221T21m/evaluation-only.json")
    assert previous["admitted"] is False and digest(previous["rows"])==previous["sha256"]
    excluded.update(key(*r) for r in previous["rows"])
    source_counts["previous_move_eval"]=len(previous["rows"])
    rng=random.Random(seed);rows=[];seen=set(excluded)
    if verify_existing:
        rows=read(HERE/"evaluation-only.json")["rows"]
    else:
        # Frozen, balanced boundary set: 0, 1, 0x7f, 0x80, 0xff and unfamiliar bytes.
        for low in (0,1,127,128,255,0,1,127,128,255,2,0x33,0x55,0x81,0xa7,0xfe):
            for _ in range(1000):
                d=rng.getrandbits(32);s=(rng.getrandbits(32)&0xffffff00)|low;cc=rng.randrange(32)
                if d<256 or key(d,s,cc) in seen:continue
                rows.append([d,s,cc]);seen.add(key(d,s,cc));break
            else:raise ValueError("insufficient disjoint inputs")
    assert len(rows)==len({key(*r) for r in rows})==16 and not excluded&{key(*r) for r in rows}
    # Independent C reference on the actual frozen inputs.
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        exe=Path(tmp)/"ref.exe"
        subprocess.run([worker.cc,"-std=c11","-Wall","-Wextra","-Werror","-O2",HERE/"reference.c","-o",exe],check=True,timeout=30)
        raw=subprocess.check_output([exe],input="".join("%d %d %d\n"%tuple(r) for r in rows).encode(),timeout=8)
    expected=[list(map(int,l.split())) for l in raw.decode().splitlines()]
    assert expected==[list(solve(*r)) for r in rows]
    regression=[r for r,c in zip(old["regression"],old["regression_cases"]) if c[0] in (1,2)]
    assert len(regression)==4
    obj=dict(scope="evaluation_only",admitted=False,lineage=line,rows=rows,expected=expected,sha256=digest(rows),
             regression=regression,regression_sha256=digest(regression),excluded_projection_count=len(excluded),
             source_projection_counts=source_counts,unrecognized_counts=unknown,overlap=0,c_reference=16)
    if verify_existing:
        assert obj==read(HERE/"evaluation-only.json"),"frozen manifest mismatch"
    else:save(HERE/"evaluation-only.json",obj)
    print(json.dumps({k:v for k,v in obj.items() if k not in ("rows","expected","regression","lineage")}),flush=True)
def evaluate(root,wait):
    from independent_eval44 import REV,admission,priority,worker,gate,gpu,interactive_busy,Deferred,pad_rows,flags
    from oracle_routing_v1 import bridge
    from lineage import verify
    lab=root/"oracle-fusion/evolution-lab";runs=root/"olie-specialist-c68k-arm64-v1/runs"
    f=read(HERE/"evaluation-only.json");line=f["lineage"];rows=f["rows"];reg=f["regression"]
    assert f["admitted"] is False and digest(rows)==f["sha256"] and digest(reg)==f["regression_sha256"]
    assert verify(runs,line["child"],line["child_report_sha256"],REV,read(root/"oracle-fusion/fusion20-eval44/result.json"))==line
    assert [list(solve(*r)) for r in rows]==f["expected"]
    if any(read(p).get("status")=="evaluated" for p in HERE.glob("result-*.json")):raise ValueError("already evaluated")
    q="RetroShopPT/ORACLE-MATRIX-GRID@6ebd1d75a6755eb62894b22ec601057afb2bdaae"
    retrieved=bridge.ask(None,None,"/project "+q+" Paired evidence qualification")
    new=bridge.ask(None,None,"/project "+q+" MOVE.B separate low byte and CCR short requests counterexamples")
    ev=dict(scope="same fixed experimental parent model; direct vs separate model subtask requests + typed composition, not training",
            model_revision=REV,adapter=line["parent"],adapter_sha256=line["parent_artifacts"]["adapter_model.safetensors"],
            holdout_sha256=f["sha256"],regression_sha256=f["regression_sha256"],training=False,promoted=False,production_changed=False,
            oracle_prior=dict(related=retrieved["status"],target=new["status"]),max_new_tokens=24,split_max_new_tokens=[12,12])
    os.environ.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",HF_HUB_DISABLE_TELEMETRY="1")
    try:
        worker.guard()
        with admission(root,wait) as (info,began):
            ev["admission"]=info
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
            torch.manual_seed(261221);torch.set_num_threads(4);torch.cuda.set_per_process_memory_fraction(.80)
            model=root/"hf/hub/models--Qwen--Qwen2.5-Coder-1.5B-Instruct/snapshots"/REV
            if (model/"model.safetensors").stat().st_size!=3087467144:raise Deferred("base_model_unavailable")
            check();t0=time.monotonic()
            tok=AutoTokenizer.from_pretrained(model,local_files_only=True,trust_remote_code=False)
            m=None
            try:
                m=AutoModelForCausalLM.from_pretrained(model,local_files_only=True,trust_remote_code=False,use_safetensors=True,
                    quantization_config=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type="nf4",bnb_4bit_use_double_quant=True,bnb_4bit_compute_dtype=torch.float16),device_map={"":0},dtype=torch.float16)
                m=prepare_model_for_kbit_training(m,use_gradient_checkpointing=False)
                m=PeftModel.from_pretrained(m,runs/line["parent"]/"adapter",adapter_name="parent",local_files_only=True,is_trainable=False)
                m.eval();m.config.use_cache=True
                for p in m.parameters():p.requires_grad_(False)
                load_s=time.monotonic()-t0;check()
                pad=tok.pad_token_id if tok.pad_token_id is not None else tok.eos_token_id
                def encode(system,question):
                    return tok.apply_chat_template([{"role":"system","content":system},{"role":"user","content":question}],tokenize=True,add_generation_prompt=True,return_tensors="pt")[0].tolist()
                prompts={"direct":[encode(DIRECT,prompt(*r)) for r in rows],
                         "byte":[encode(BYTE,byte_prompt(*r)) for r in rows],
                         "ccr":[encode(CCR,ccr_prompt(*r)) for r in rows]}
                decoded={k:[] for k in prompts};times={k:[] for k in prompts}
                free,_=torch.cuda.mem_get_info();size=4 if free>=3*1024**3 else 2 if free>=2*1024**3 else 1
                torch.cuda.reset_peak_memory_stats()
                def generate(group,tokens):
                    check();p,mask,_=pad_rows(group,pad,left=True)
                    x=torch.tensor(p,device="cuda");attention=torch.tensor(mask,device="cuda")
                    t=time.monotonic();z=m.generate(x,attention_mask=attention,do_sample=False,max_new_tokens=tokens,pad_token_id=pad)
                    elapsed=time.monotonic()-t
                    out=tok.batch_decode(z[:,x.shape[1]:],skip_special_tokens=True);del x,attention,z
                    return out,elapsed
                with torch.inference_mode():
                    for offset in range(0,len(rows),size):
                        order=("direct","byte","ccr") if (offset//size)%2==0 else ("byte","ccr","direct")
                        for k in order:
                            out,elapsed=generate(prompts[k][offset:offset+size],24 if k=="direct" else 12);decoded[k].extend(out);times[k].append(elapsed)
                    before,af=diagnostic(rows,decoded["direct"]);after,bf=assess(rows,decoded["byte"],decoded["ccr"],f["expected"])
                    assisted=[a+b for a,b in zip(times["byte"],times["ccr"])]
                    ev.update(direct=before,assisted=after,gains=sum(b and not a for a,b in zip(af,bf)),regressions=sum(a and not b for a,b in zip(af,bf)),
                              generation_seconds={k:round(sum(v),3) for k,v in {**times,"assisted":assisted}.items()},
                              batch_p50_seconds={k:round(statistics.median(v),3) for k,v in {**times,"assisted":assisted}.items()},batch_size=size,load_seconds=round(load_s,3),tool_reference=len(rows))
                    regress=[encode("Solve the trace. Output only an unsigned decimal integer.",r["prompt"]) for r in reg];decoded_reg=[]
                    for offset in range(0,len(regress),size):
                        out,_=generate(regress[offset:offset+size],16);decoded_reg.extend(out)
                    reg_flags=flags(reg,decoded_reg)["semantic"]
                    ev["regression"]=dict(total=len(reg),actual=sum(reg_flags),previous=1,unchanged=sum(reg_flags)==1)
                check();ev.update(status="evaluated",peak_bytes=torch.cuda.max_memory_allocated())
            finally:
                if m is not None:del m
                gc.collect();torch.cuda.empty_cache()
    except Deferred as e:ev.update(status="deferred",reason=str(e))
    except (ValueError,OSError,RuntimeError) as e:ev.update(status="blocked",reason=type(e).__name__)
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    save(HERE/f"result-{stamp}.json",ev)
    print(json.dumps(ev),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mode",choices=("prepare","evaluate"));p.add_argument("--root",type=Path,required=True);p.add_argument("--seed",type=int);p.add_argument("--wait",type=int,default=90);p.add_argument("--pool-seeds",type=int,nargs=3);p.add_argument("--verify-existing",action="store_true");a=p.parse_args()
    init(a.root)
    if a.mode=="prepare":
        if a.pool_seeds is None or (a.seed is None and not a.verify_existing):raise ValueError("private holdout and old pool seeds required")
        prepare(a.root,a.seed,a.pool_seeds,a.verify_existing)
    else:evaluate(a.root,a.wait)
