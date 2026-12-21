"""Checkpoint-integrated new curriculum trial; no live worker changes."""
import argparse
import json
import math
import random
from pathlib import Path
import sys
import time
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import trial45 as old
import checkpoint45 as cp
import qlora_recovery45 as micro

TOTAL=42
CHUNK=14

class Journal(old.Journal):
    @classmethod
    def open(cls,out,identity):
        if not out.exists():return cls(out,{"identity":identity})
        j=cls.__new__(cls);j.out=out
        j.row=json.loads((out/"result.json").read_bytes())
        if j.row["identity"]!=identity or j.row.get("test_opened") or j.row.get("promoted") or j.row["status"] not in ("started","baseline_validation","training","paused_chunk","interrupted_resource","candidate_validation"):
            raise ValueError("cannot resume terminal or incompatible trial")
        return j

def baseline(engine,read,j,parse):
    val=read("validation")
    p=j.out/"baseline.json"
    want=j.row.get("baseline_sha256")
    if want:
        b=old.verified_json(p,want)
        if b["ids"]!=[r["id"] for r in val] or len(b["outputs"])!=len(val):raise ValueError("baseline identity")
        return val,b
    if j.row["optimizer_updates"] or (j.out/"checkpoints").exists():raise ValueError("baseline missing after training started")
    j.update(status="baseline_validation")
    outputs,seconds=engine.evaluate(val,base=True)
    b={"ids":[r["id"] for r in val],"outputs":outputs,"seconds":seconds}
    micro.atomic_json(p,b)
    score=old.score(val,outputs,outputs,parse)
    j.update(baseline_sha256=old.sha(p),baseline_validation={"correct":score["baseline"],"total":score["total"],"diagnostics":score["baseline_diagnostics"],"generation_seconds":seconds},status="training")
    return val,b

class Engine(old.LocalEngine):
    def train_chunk(self,rows,j,identity):
        torch=self.torch;self.check()
        if torch.cuda.mem_get_info()[0]<2*1024**3:raise old.Deferred("fixed_train_batch_resource_gate")
        self.m.train();self.m.config.use_cache=False
        params=[p for p in self.m.parameters() if p.requires_grad]
        opt=torch.optim.AdamW(params,lr=.00005)
        random.seed(261219);torch.manual_seed(261219)
        prompts=[self.ids(r["prompt"]) for r in rows]
        targets=[self.tok(r["answer"]+self.tok.eos_token,add_special_tokens=False,return_tensors="pt").input_ids[0].tolist() for r in rows]
        cpid=dict(identity,baseline_sha256=j.row["baseline_sha256"],
                  token_order=__import__("hashlib").sha256(json.dumps([prompts,targets],separators=(",",":")).encode()).hexdigest())
        root=j.out/"checkpoints"
        losses=[]
        if root.exists():
            if any(p.name.startswith("step-") for p in root.iterdir()):
                losses=cp.restore(root,cpid,self.m,opt,TOTAL)
            elif j.row["optimizer_updates"]:raise ValueError("missing committed checkpoint")
        if len(losses)<j.row["optimizer_updates"]:raise ValueError("checkpoint behind journal")
        j.update(status="training",optimizer_updates=len(losses),resumed_at=len(losses))
        start=time.monotonic();checkpoint_seconds=0.
        for n in range(len(losses),min(TOTAL,len(losses)+CHUNK)):
            self.check();i=n*2
            seqs=[a+b for a,b in zip(prompts[i:i+2],targets[i:i+2])]
            labels=[[-100]*len(a)+b for a,b in zip(prompts[i:i+2],targets[i:i+2])]
            p,mask,labs=self.rt.pad_rows(seqs,self.pad,labels=labels)
            x=torch.tensor(p,device="cuda");att=torch.tensor(mask,device="cuda");lab=torch.tensor(labs,device="cuda")
            opt.zero_grad(set_to_none=True)
            loss=self.m(input_ids=x,attention_mask=att,labels=lab).loss
            value=loss.item()
            if not math.isfinite(value):raise ValueError("nonfinite loss")
            loss.backward();torch.nn.utils.clip_grad_norm_(params,1.);opt.step()
            losses.append(value);del loss,x,att,lab
            t=time.monotonic();latest=cp.save(root,cpid,self.m,opt,losses,TOTAL);micro.prune(root,latest)
            checkpoint_seconds+=time.monotonic()-t
            j.update(optimizer_updates=len(losses))
        return {"optimizer_updates":len(losses),"seconds":time.monotonic()-start,"checkpoint_seconds":checkpoint_seconds,"mean_loss":sum(losses)/len(losses)}

def workflow(engine,read,j,parse,identity):
    val,b=baseline(engine,read,j,parse)
    train=read("train")
    result=engine.train_chunk(train,j,identity)
    chunks=list(j.row.get("chunks",[]))+[result]
    if result["optimizer_updates"]!=TOTAL:
        j.update(status="paused_chunk",chunks=chunks,training=False);return
    j.update(status="candidate_validation",chunks=chunks,training=True)
    outputs,seconds=engine.evaluate(val,base=False)
    score=old.score(val,b["outputs"],outputs,parse)
    j.update(validation=score,validation_generation_seconds=seconds,validation_gate=old.qualifies(score))
    if not old.qualifies(score):
        j.update(status="rejected_validation",accepted_experimental=False);return
    frozen=engine.freeze();j.update(frozen_artifacts=frozen)
    j.test_once()
    test=read("test");before,after,timing=engine.paired(test)
    result=old.score(test,before,after,parse)
    j.update(status="evaluated_test",test=result,test_generation_seconds=timing,test_evaluated=True,accepted_experimental=old.qualifies(result))

def run(root,experiment,want):
    pack=experiment/"pack";protocol=experiment/"protocol.json";out=experiment/"run"
    p,m=old.initial_config(root,pack,protocol,want)
    r=p["recovery"]
    if (r["chunk_steps"],r["retain"],r["checkpoint_every_update"],r["test_once"])!=(CHUNK,2,True,True) or r["runner_sha256"]!=old.sha(__file__) or r["generator_sha256"]!=old.sha(HERE/"prepare_resume45.py") or r["generator_sha256"]!=m["new_generator_sha256"]:
        raise ValueError("recovery protocol")
    ident={"protocol_sha256":want,"manifest_sha256":p["manifest_sha256"]}
    rt=old.Runtime(root)
    try:
        with rt.admission(30) as (info,began):
            if micro.fingerprint(root,rt)!=r["identity"]:raise ValueError("environment identity")
            j=Journal.open(out,ident);engine=None
            try:
                j.update(admission=info)
                engine=Engine(rt,began,p,out)
                workflow(engine,lambda s:old.load_split(pack,m,s),j,rt.parse,ident)
            except old.Deferred as e:
                j.update(status="interrupted_resource",reason=str(e),sample=rt.last_sample)
            except Exception as e:
                j.update(status="failed",reason=type(e).__name__);raise
            finally:
                if engine is not None:engine.close()
            return j.row
    except old.Deferred as e:return {"status":"deferred","reason":str(e)}
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("root",type=Path);a.add_argument("experiment",type=Path);a.add_argument("sha");p=a.parse_args()
    print(json.dumps(run(p.root,p.experiment,p.sha),sort_keys=True))
