"""Local-only exact-answer model probe. Evaluation only, never train on its cases."""
import argparse
import hashlib
import json
import math
import random
import re
import statistics
import time
import urllib.request
from http.client import HTTPException
from urllib.parse import urlparse
import ollama_residency as gpu

def cases(seed):
    r = random.Random(seed)
    out = []
    def add(domain, prompt, answer):
        out.append(dict(id=f"{domain}-{len(out):02}", domain=domain,
                        prompt=prompt, expected=str(answer)))
    for i in range(4):
        v = r.randrange(128, 256)
        add("m68k", f"M68000: EXT.W D0 with the low byte 0x{v:02X}. Give the signed decimal value of the resulting low word. Answer only the integer.", v-256)
        v = r.randrange(0, 2**16); shift = r.randrange(1, 8)
        add("arm64", f"AArch64: LSR W0, W1, #{shift}, W1=0x{v:04X}. Give unsigned decimal W0. Answer only the integer.", v >> shift)
        a,b = r.randrange(8,128),r.randrange(8,128)
        add("programming", f"Python 3: what is ({a} ^ {b}) & 31? Answer only the integer.", (a^b)&31)
        a,b = r.randrange(2, 24), r.randrange(2, 24)
        add("pt", f"Uma caixa tem {a} unidades. Há {b} caixas iguais. Quantas unidades existem? Responde apenas com o número inteiro.", a*b)
        v = r.randrange(1, 128); raw = 256-v
        add("m68k", f"M68000: BRA.B at 0x1000 has displacement byte 0x{raw:02X}. Branch base is 0x1002. Give the target address in decimal. Ignore alignment exceptions. Answer only the integer.", 0x1002-v)
        v = r.randrange(128,256)
        add("arm64", f"AArch64: SXTB W0, W1, low byte of W1=0x{v:02X}. Interpret result W0 as signed 32-bit decimal. Answer only the integer.", v-256)
    r.shuffle(out)
    return out

def fingerprint(rows):
    return hashlib.sha256(json.dumps(rows,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()

def percentile(vals, p):
    return round(sorted(vals)[max(0,math.ceil(p*len(vals))-1)],3) if vals else None

def _unique_json_object(pairs):
    """Reject ambiguous wire data; never echo field names or values."""
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("duplicate NDJSON field")
        obj[key] = value
    return obj


def _invalid_constant(_):
    raise ValueError("non-JSON NDJSON constant")


def _ollama_frame(raw, decoder):
    """Validate the native chat fields consumed by this text-only probe.

    Missing optional fields and unknown extensions remain compatible. An
    explicitly malformed field must not be coerced to empty text or silently
    ignored before a terminal stop. Does not attest the engine or its answer.
    """
    # Normal HTTP NDJSON object frames are UTF-8 bytes. Opening brace and
    # non-NUL second byte exclude UTF-16/32 object prefixes and all BOMs.
    # Preserve the stdlib's surrogatepass behavior and delegate unusual
    # encodings/types to its original path; no shared decoder across streams.
    if type(raw) is bytes and raw.startswith(b"{") and raw[1:2] != b"\0":
        obj = decoder.decode(raw.decode("utf-8", "surrogatepass"))
    else:
        obj = json.loads(raw, object_pairs_hook=_unique_json_object,
                         parse_constant=_invalid_constant)
    if type(obj) is not dict:
        raise ValueError("NDJSON frame must be an object")
    if "error" in obj:
        raise RuntimeError("API error")
    message = obj.get("message", {})
    if type(message) is not dict:
        raise ValueError("invalid NDJSON message")
    for key in ("content", "thinking"):
        if key in message and type(message[key]) is not str:
            raise ValueError("invalid NDJSON text")
    if "done" in obj and type(obj["done"]) is not bool:
        raise ValueError("invalid NDJSON done flag")
    if "done_reason" in obj:
        reason = obj["done_reason"]
        if type(reason) is not str or (reason and obj.get("done") is not True):
            raise ValueError("invalid NDJSON finish reason")
    for key in ("eval_count", "eval_duration"):
        if key in obj and (type(obj[key]) is not int or
                           not 0 <= obj[key] <= 2**63 - 1):
            raise ValueError("invalid NDJSON evaluation metric")
    return obj


def parse_stream(lines, backend, clock=time.monotonic):
    chunks=[]; ttft=None; finish=None; tokens=None; tps=None; done=False
    decoder = (json.JSONDecoder(object_pairs_hook=_unique_json_object,
                                parse_constant=_invalid_constant)
               if backend == "ollama" else None)
    for raw in lines:
        raw=raw.strip()
        if not raw: continue
        if backend=="llama":
            if not raw.startswith(b"data:"): continue
            raw=raw[5:].strip()
            if raw==b"[DONE]": done=True; break
        obj=_ollama_frame(raw, decoder) if backend=="ollama" else json.loads(raw)
        if "error" in obj: raise RuntimeError("API error")
        if backend=="llama":
            choices=obj.get("choices",[])
            choice=choices[0] if choices else {}
            content=choice.get("delta",{}).get("content") or ""
            finish=choice.get("finish_reason") or finish
            tokens=obj.get("usage",{}).get("completion_tokens",tokens)
            timings=obj.get("timings",{})
            tps=timings.get("predicted_per_second",tps)
        else:
            content=obj.get("message",{}).get("content") or ""
            if obj.get("done") is True:
                done=True; finish=obj.get("done_reason")
                tokens=obj.get("eval_count")
                d=obj.get("eval_duration")
                if tokens is not None and d and d>0: tps=tokens*1e9/d
        if content:
            if not isinstance(content,str):raise ValueError("non-text content")
            if ttft is None:ttft=clock()
            chunks.append(content)
        if backend=="ollama" and done:break
    return dict(answer="".join(chunks).strip(), first_content=ttft, finish=finish, terminal=done, completed=done and finish=="stop", tokens=tokens, tokens_per_second=tps)

def classify(answer, expected, completed):
    if not completed:return "incomplete"
    if answer==expected:return "exact"
    if not answer:return "empty"
    if re.fullmatch(r"[+-]?\d+",answer):
        return "format_numeric_match" if int(answer)==int(expected) else "wrong_integer"
    values=re.findall(r"(?<![\w.])[+-]?\d+(?![\w.])",answer)
    if len(values)==1 and int(values[0])==int(expected):return "format_possible_match"
    return "non_exact_or_ambiguous"

class ProbeInterrupted(RuntimeError):
    """Transport outcome is uncertain; caller must stop and verify backend idle."""
    def __init__(self, case_id, reason, elapsed_ms, phase=None):
        self.case_id = case_id
        self.reason = reason
        self.elapsed_ms = elapsed_ms
        self.phase = phase
        super().__init__(f"probe interrupted: {case_id}: {reason}")

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

class ResidencyDeferred(RuntimeError):
    """No request was dispatched: observed residency violated the pinned mode."""

class ResidencyUnverified(RuntimeError):
    """A request completed, but its result cannot enter the verified checkpoint."""


def run(base, model, backend, seed, guard=None, *, checkpoint=None,
        keep_alive_s=None, observe_residency=None, observe_processes=None):
    strict = observe_processes is not None
    if strict and (not callable(observe_processes) or observe_residency is not None):
        raise ValueError("strict residency requires one process snapshot callback")
    explicit = keep_alive_s is not None or observe_residency is not None or strict
    if explicit and (backend != "ollama" or checkpoint is None or
            not callable(guard) or (not strict and not callable(observe_residency)) or
            type(keep_alive_s) is not int or not 1 <= keep_alive_s <= 60):
        raise ValueError("explicit bounded Ollama residency requires a checkpoint, live guard and observer")
    # Observer is caller-owned live telemetry under the same lease. This module
    # never acquires a lease, separately preloads/evicts a model, or bypasses a gate.
    if checkpoint is not None and not callable(guard):
        raise ValueError("checkpointed execution requires the caller's live resource guard")
    if guard is None:guard=lambda:None
    addr=urlparse(base)
    if addr.scheme!="http" or addr.hostname not in ("127.0.0.1","::1","localhost") or addr.username or addr.password or addr.path not in ("","/") or addr.query or addr.fragment:raise ValueError("only a loopback HTTP endpoint")
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    rows=cases(seed); result=[]
    if checkpoint is not None:
        scope=dict(suite_sha256=fingerprint(rows),
            base=base, model=model, backend=backend, seed=seed,
            temperature=0, max_tokens=96, context=1024, protocol=4 if strict else (3 if explicit else 2))
        if explicit:
            scope.update(keep_alive_s=keep_alive_s, residency_contract=gpu.CONTRACT if strict else "cold_then_resident")
        result=checkpoint.begin(rows, scope)
    session_start=len(result)
    # One independent request per case, no conversation/tools. Same generation cap.
    for row in rows[len(result):]:
        guard()
        observed=None
        if explicit:
            if strict:
                try:
                    observed, _ = gpu.snapshot(observe_processes(), model,
                        checkpoint.identity["model_revision"], 1024)
                except (OSError, ValueError, RuntimeError, HTTPException):
                    raise ResidencyDeferred("process snapshot not verified") from None
            else:
                observed=observe_residency()
            wanted="cold" if len(result)==session_start else "resident"
            if observed != wanted:
                raise ResidencyDeferred("expected "+wanted+" before next request")
        messages=[{"role":"user","content":row["prompt"]}]
        if backend=="llama":
            payload=dict(model=model,messages=messages,temperature=0,seed=seed,max_tokens=96,stream=True,stream_options={"include_usage":True})
            endpoint=endpoint_for(backend)
        else:
            payload=dict(model=model,messages=messages,stream=True,options=dict(temperature=0,seed=seed,num_predict=96,num_ctx=1024))
            endpoint=endpoint_for(backend)
            if explicit:
                payload["keep_alive"]=keep_alive_s
        request=urllib.request.Request(base.rstrip("/")+endpoint,data=json.dumps(payload).encode(),headers={"Content-Type":"application/json"})
        start=time.monotonic()
        # The phase describes the local API boundary, not the backend cause.
        # Opening a response can include connection setup and header wait.
        phase="opening_response"
        try:
            with opener.open(request,timeout=30) as resp:
                phase="reading_stream"
                data=parse_stream(resp,backend)
                phase="finalizing_response"
        except (OSError, ValueError, RuntimeError, HTTPException) as exc:
            # Never score an ambiguous transport failure or dispatch another
            # request. The caller must confirm recovery with the existing lease
            # and backend idle checks; the durable prefix remains intact.
            raise ProbeInterrupted(row["id"], type(exc).__name__,
                                   round((time.monotonic()-start)*1000,3), phase=phase) from None
        total=(time.monotonic()-start)*1000
        if not data.pop("terminal"):
            raise ProbeInterrupted(row["id"], "MissingTerminal", round(total,3), phase="missing_terminal")
        first=data.pop("first_content")
        data["ttft_ms"]=round((first-start)*1000,3) if first is not None else None
        data["total_ms"]=round(total,3)
        # Exact answer AND complete stream, no extract-from-explanation.
        # An explicit terminal length stop is a legitimate incomplete result.
        data["diagnostic"]=classify(data["answer"],row["expected"],data["completed"])
        data["correct"]=data["diagnostic"]=="exact"
        data.update(id=row["id"],domain=row["domain"])
        if explicit:
            data["resident_before"]=observed
        if strict:
            # Even the first and final requests need post-response evidence.
            # Do not score a streamed answer if the residency sample is absent,
            # ambiguous, CPU-offloaded, or from a different model/context.
            try:
                after, metrics = gpu.snapshot(observe_processes(), model,
                    checkpoint.identity["model_revision"], 1024)
                if after != "resident":
                    raise ValueError("model not retained")
            except (OSError, ValueError, RuntimeError, HTTPException):
                raise ResidencyUnverified("post-response GPU residency unverified") from None
            data.update(metrics, resident_after=after)
        result.append(data)
        # Discard answer text; no prompts or answers in summary.
        data.pop("answer",None)
        if checkpoint is not None:checkpoint.append(data)
        print(json.dumps({"case":row["id"],"correct":data["correct"],"completed":data["completed"],"total_ms":data["total_ms"]}),flush=True)
    sessions=checkpoint.sessions() if checkpoint is not None else 1
    if sessions>1:
        # Keep timing in the local checkpoint, not in cross-session reports.
        # Older comparators also see null row metrics and cannot pool them.
        result=[dict(row,ttft_ms=None,total_ms=None,tokens_per_second=None) for row in result]
    by_domain={d:{"correct":sum(x["correct"] for x in result if x["domain"]==d),"total":sum(x["domain"]==d for x in result)} for d in sorted({x["domain"] for x in result})}
    complete=[x for x in result if x["completed"]]
    ttft=[x["ttft_ms"] for x in result if x["ttft_ms"] is not None]
    total=[x["total_ms"] for x in complete if x["total_ms"] is not None]
    tps=[x["tokens_per_second"] for x in complete if x.get("tokens_per_second") is not None]
    report=dict(timing_comparable=sessions==1, sessions=sessions, scope="synthetic exact-answer model-only loopback; not Morpheus E2E; no learning claim",suite_sha256=fingerprint(rows),model=model,backend=backend,seed=seed,correct=sum(x["correct"] for x in result),total=len(result),complete=len(complete),diagnostics={d:sum(x["diagnostic"]==d for x in result) for d in sorted({x["diagnostic"] for x in result})},by_domain=by_domain,ttft_samples=len(ttft),ttft_p50_ms=percentile(ttft,.5),ttft_p95_ms=percentile(ttft,.95),total_samples=len(total),total_p50_ms=percentile(total,.5),total_p95_ms=percentile(total,.95),tokens_per_second_median=round(statistics.median(tps),3) if tps else None,rows=result)
    if checkpoint is not None:
        # The checkpoint already pins this identity and the exact route/settings.
        # The caller is responsible for independently verifying engine/config and
        # model digest under its lease. Do not infer identity from a model alias.
        report["comparison_identity"]=dict(checkpoint.identity)
        report["comparison_settings"]=dict(backend=backend,
            route=base.rstrip("/")+endpoint_for(backend), seed=seed,
            temperature=0, max_tokens=96, context=1024)
        if explicit:
            report["comparison_settings"].update(
                keep_alive_s=keep_alive_s, residency_contract=gpu.CONTRACT if strict else "cold_then_resident")
    return report

def endpoint_for(backend):
    return "/v1/chat/completions" if backend=="llama" else "/api/chat"

def selftest():
    rows=cases(101); assert len(rows)==24 and len({x["id"] for x in rows})==24
    assert fingerprint(rows)==fingerprint(cases(101)) != fingerprint(cases(102))
    assert sum(x["domain"]=="m68k" for x in rows)==8
    assert percentile([9,1,2,3],.95)==9 and percentile([], .5) is None
    s=[b'data: {"choices":[{"delta":{"reasoning_content":"think"}}]}',b'data: {"choices":[{"delta":{"content":"1"}}]}',b'data: {"choices":[{"delta":{"content":"2"},"finish_reason":"stop"}]}',b'data: {"choices":[],"usage":{"completion_tokens":2}}',b'data: [DONE]']
    z=parse_stream(s,"llama",lambda:10); assert z["answer"]=="12" and z["completed"] and z["tokens"]==2
    assert not parse_stream(s[:-1],"llama")["completed"]
    assert not parse_stream([b'data: {"choices":[{"delta":{"content":"12"},"finish_reason":"length"}]}',b'data: [DONE]'],"llama")["completed"]
    s=[b'{"message":{"thinking":"42"}}',b'{"message":{"content":"7"}}',b'{"done":true,"done_reason":"stop","eval_count":2,"eval_duration":1000000000}']
    z=parse_stream(s,"ollama",lambda:10);assert z["answer"]=="7" and z["completed"] and z["tokens_per_second"]==2
    assert not parse_stream(s[:-1],"ollama")["completed"]
    assert classify("12","12",True)=="exact"
    assert classify("012","12",True)=="format_numeric_match"
    assert classify("13","12",True)=="wrong_integer"
    assert classify("Result: 12","12",True)=="format_possible_match"
    assert classify("12","12",False)=="incomplete"
    assert classify("5 + 7 = 12","12",True)=="non_exact_or_ambiguous"
    print("15 assertion groups passed")
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--selftest",action="store_true");p.add_argument("--base");p.add_argument("--model");p.add_argument("--backend",choices=["llama","ollama"]);p.add_argument("--seed",type=int)
    a=p.parse_args()
    if a.selftest:selftest()
    else:
        if None in (a.base,a.model,a.backend,a.seed):p.error("base, model, backend, seed required")
        print(json.dumps(run(a.base,a.model,a.backend,a.seed)))

