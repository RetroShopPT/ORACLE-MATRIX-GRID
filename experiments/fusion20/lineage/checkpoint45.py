"""Experimental immutable, integrity-checked adapter checkpoints.
Caller must hold the trial's exclusive lock, use a private directory, and
checkpoint only after an optimizer update. Never load untrusted checkpoints.
"""
import hashlib
import json
import os
import random
import re
import tempfile
from pathlib import Path
import torch

def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024*1024), b""):
            h.update(chunk)
    return h.hexdigest()

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)

def sync_dir(path):
    # Windows provides atomic same-volume rename but no portable dir fsync.
    if os.name != "nt":
        fd = os.open(path, os.O_RDONLY)
        try: os.fsync(fd)
        finally: os.close(fd)

def named(model, optimizer):
    pairs = [(n,p) for n,p in model.named_parameters() if p.requires_grad]
    names = {id(p):n for n,p in pairs}
    ordered = [[names[id(p)] for p in group["params"]] for group in optimizer.param_groups]
    flat = [n for group in ordered for n in group]
    if len(flat) != len(pairs) or set(flat) != set(names.values()):
        raise ValueError("optimizer must cover trainable parameters exactly")
    return pairs, ordered

def shape_info(pairs):
    return [[n,list(p.shape),str(p.dtype)] for n,p in pairs]

def save(root, identity, model, optimizer, losses, total):
    root = Path(root)
    step = len(losses)
    if not 0 < step <= total: raise ValueError("cursor")
    if not all(isinstance(x,(float,int)) and __import__("math").isfinite(x) for x in losses):
        raise ValueError("nonfinite losses")
    pairs, order = named(model, optimizer)
    target = root / f"step-{step:08d}"
    root.mkdir(exist_ok=True, parents=True)
    if target.exists(): raise FileExistsError(target)
    stage = Path(tempfile.mkdtemp(prefix=".pending-", dir=root))
    gpu = any(p.is_cuda for _,p in pairs)
    state = {"weights":{n:p.detach().cpu().clone() for n,p in pairs},
             "optimizer":optimizer.state_dict(), "python_rng":random.getstate(),
             "torch_rng":torch.get_rng_state(),
             "cuda_rng":torch.cuda.get_rng_state_all() if gpu else [],
             "losses":list(losses)}
    payload = stage / "state.pt"
    with payload.open("xb") as f:
        torch.save(state, f); f.flush(); os.fsync(f.fileno())
    meta = {"schema":1,"step":step,"total":total,"identity":json.loads(canonical(identity)),
            "order":order,"shapes":shape_info(pairs),"cuda":gpu,
            "payload_bytes":payload.stat().st_size,"payload_sha256":digest(payload)}
    with (stage/"manifest.json").open("x", encoding="utf-8") as f:
        f.write(canonical(meta)); f.flush(); os.fsync(f.fileno())
    sync_dir(stage)
    os.rename(stage, target)
    sync_dir(root)
    return target

def restore(root, identity, model, optimizer, total):
    root = Path(root)
    # Ignore uncommitted staging dirs. Never silently fall back from a corrupt
    # or incompatible committed latest checkpoint.
    candidates = sorted(p for p in root.iterdir() if re.fullmatch(r"step-[0-9]{8}",p.name))
    if not candidates: raise FileNotFoundError("no committed checkpoint")
    path = candidates[-1]
    if path.is_symlink() or not path.is_dir(): raise ValueError("checkpoint path")
    manifest = path/"manifest.json"; payload = path/"state.pt"
    if any(p.is_symlink() or not p.is_file() for p in (manifest,payload)):
        raise ValueError("incomplete committed checkpoint")
    meta = json.loads(manifest.read_text(encoding="utf-8"))
    pairs, order = named(model, optimizer)
    gpu = any(p.is_cuda for _,p in pairs)
    step = int(path.name[5:])
    if (meta["schema"],meta["step"],meta["total"],meta["identity"],meta["order"],meta["shapes"],meta["cuda"]) != (1,step,total,json.loads(canonical(identity)),order,shape_info(pairs),gpu) or not 0 < step <= total:
        raise ValueError("checkpoint identity/cursor mismatch")
    if payload.stat().st_size != meta["payload_bytes"] or digest(payload) != meta["payload_sha256"]:
        raise ValueError("checkpoint payload integrity")
    state = torch.load(payload, map_location="cpu", weights_only=True)
    if len(state["losses"]) != step or set(state["weights"]) != {n for n,_ in pairs}:
        raise ValueError("checkpoint state mismatch")
    for n,p in pairs:
        w=state["weights"][n]
        if w.shape != p.shape or w.dtype != p.dtype: raise ValueError("weight mismatch")
    if gpu and len(state["cuda_rng"]) != torch.cuda.device_count(): raise ValueError("CUDA topology mismatch")
    # Caller must discard the model and optimizer after any restore exception.
    with torch.no_grad():
        for n,p in pairs: p.copy_(state["weights"][n])
    optimizer.load_state_dict(state["optimizer"])
    random.setstate(state["python_rng"])
    torch.set_rng_state(state["torch_rng"])
    if gpu: torch.cuda.set_rng_state_all(state["cuda_rng"])
    return list(state["losses"])
