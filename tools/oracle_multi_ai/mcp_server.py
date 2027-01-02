#!/usr/bin/env python3
"""Restricted stdio MCP bridge for OpenMausBot and similar clients. No shell or cloud tools."""
import json
import sys
import workflow_bridge as w
import coordinator as c
import route_policy as routing

VERSION="1.4.0-alpha.3"
SUPPORTED=("2025-11-25","2025-06-18","2025-03-26","2024-11-05")
LIMIT=65536
SCHEMA_EMPTY={"type":"object","properties":{},"additionalProperties":False}
TOOLS=[
 {"name":"oracle_route_plan","description":"Recommend local-first route under zero cloud budget; no inference or API calls.","inputSchema":{"type":"object","properties":{"role":{"type":"string","enum":list(routing.ROLES)}},"required":["role"],"additionalProperties":False},"annotations":{"readOnlyHint":True}},
 {"name":"oracle_status","description":"Read aggregate GRID health and provider configuration; no model inference.","inputSchema":SCHEMA_EMPTY,"annotations":{"readOnlyHint":True}},
 {"name":"oracle_queue_task","description":"Queue a fixed read-only check, or a review-only plan. No shell, external API or Git writes.","inputSchema":{"type":"object","properties":{"request_id":{"type":"string","maxLength":64},"kind":{"type":"string","enum":list(w.KINDS)}},"required":["request_id","kind"],"additionalProperties":False},"annotations":{"destructiveHint":False,"idempotentHint":True}},
 {"name":"oracle_task_result","description":"Read result of a previously queued local task by ID.","inputSchema":{"type":"object","properties":{"request_id":{"type":"string","maxLength":64}},"required":["request_id"],"additionalProperties":False},"annotations":{"readOnlyHint":True}},
 {"name":"oracle_task_plan","description":"Return steps of a fixed workflow without executing it.","inputSchema":{"type":"object","properties":{"kind":{"type":"string","enum":list(w.KINDS)}},"required":["kind"],"additionalProperties":False},"annotations":{"readOnlyHint":True}},
 {"name":"oracle_shift_brief","description":"Prepare a reviewed public creative brief for manual SHIFT AI handoff. Does not upload, pay or generate.","inputSchema":{"type":"object","properties":{"media_type":{"type":"string","enum":["image","video","avatar","voiceover"]},"brief":{"type":"string","maxLength":2048},"reviewed_public":{"type":"boolean"},"rights_confirmed":{"type":"boolean"}},"required":["media_type","brief","reviewed_public"],"additionalProperties":False},"annotations":{"readOnlyHint":True}}
]

def call(name,args):
    if not isinstance(args,dict): raise ValueError("invalid_arguments")
    if name=="oracle_route_plan" and set(args)=={"role"}: return routing.current_plan(**args)
    if name=="oracle_status" and not args: return w.safe_summary(c.status())
    if name=="oracle_queue_task" and set(args)=={"request_id","kind"}: return w.submit(**args)
    if name=="oracle_task_result" and set(args)=={"request_id"}: return w.get_task(**args)
    if name=="oracle_task_plan" and set(args)=={"kind"}: return w.plan(**args)
    if name=="oracle_shift_brief" and {"media_type","brief","reviewed_public"}<=set(args)<= {"media_type","brief","reviewed_public","rights_confirmed"}:
        return w.creative_brief(**args)
    raise ValueError("unknown_tool_or_arguments")

def success(rid,result): return {"jsonrpc":"2.0","id":rid,"result":result}
def error(rid,code,message): return {"jsonrpc":"2.0","id":rid,"error":{"code":code,"message":message}}

class Session:
    def __init__(self): self.ready=False; self.initialized=False
    def handle(self,msg):
        if not isinstance(msg,dict) or msg.get("jsonrpc")!="2.0" or not isinstance(msg.get("method"),str):
            return error(None,-32600,"Invalid request")
        rid=msg.get("id")
        meth=msg["method"]; params=msg.get("params",{})
        if meth=="notifications/initialized" and "id" not in msg:
            self.ready=self.initialized;return None
        if "id" not in msg: return None
        if type(rid) not in (int,str): return error(None,-32600,"Invalid id")
        if not isinstance(params,dict): return error(rid,-32602,"Invalid params")
        if meth=="initialize":
            if self.initialized: return error(rid,-32600,"Already initialized")
            ver=params.get("protocolVersion")
            if not isinstance(ver,str): return error(rid,-32602,"Protocol version required")
            self.initialized=True
            return success(rid,{"protocolVersion":ver if ver in SUPPORTED else SUPPORTED[0],
                                "capabilities":{"tools":{"listChanged":False}},
                                "serverInfo":{"name":"oracle-grid-restricted","version":VERSION}})
        if meth=="ping": return success(rid,{})
        if not self.ready: return error(rid,-32600,"Initialize first")
        if meth=="tools/list": return success(rid,{"tools":TOOLS})
        if meth=="tools/call":
            try:
                output=call(params.get("name"),params.get("arguments",{}))
                return success(rid,{"content":[{"type":"text","text":json.dumps(output,ensure_ascii=True)}],"isError":False})
            except Exception as exc:
                return success(rid,{"content":[{"type":"text","text":"Blocked: "+type(exc).__name__}],"isError":True})
        return error(rid,-32601,"Method not found")

def main():
    session=Session()
    while True:
        raw=sys.stdin.buffer.readline(LIMIT+1)
        if not raw: return
        if len(raw)>LIMIT:
            # Close on oversize instead of consuming an unbounded line.
            return
        try: answer=session.handle(json.loads(raw))
        except (ValueError,TypeError): answer=error(None,-32700,"Parse error")
        if answer is not None:
            sys.stdout.write(json.dumps(answer,ensure_ascii=True,separators=(",",":"))+"\n");sys.stdout.flush()

if __name__=="__main__": main()
