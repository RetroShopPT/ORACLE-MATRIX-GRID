#!/usr/bin/env node
// Portable read-only Oracle snapshot MCP; no network, shell, credentials, or queue mutations.
'use strict';
const fs=require('node:fs');
const path=require('node:path');
const readline=require('node:readline');
const FILE=path.join(__dirname,'oracle-snapshot.json');
const LIMIT=16384;
const TTL=900000;
const VERSIONS=['2025-11-25','2025-06-18','2025-03-26','2024-11-05'];
const KINDS=['grid_status','llapi_candidate_plan','synthetic_probe_plan'];
const tools=[
 {name:'oracle_status_snapshot',description:'Read the last transferred aggregate GRID snapshot; freshness is explicit. No network or execution.',inputSchema:{type:'object',properties:{},additionalProperties:false},annotations:{readOnlyHint:true}},
 {name:'oracle_routine_plan',description:'Return a fixed routine plan for manual review. Does not schedule or execute any job.',inputSchema:{type:'object',properties:{kind:{type:'string',enum:KINDS}},required:['kind'],additionalProperties:false},annotations:{readOnlyHint:true}}
];
function snapshot(){
 const stat=fs.lstatSync(FILE);
 if(!stat.isFile()||stat.isSymbolicLink()||stat.size>LIMIT)throw Error('snapshot_invalid');
 const data=JSON.parse(fs.readFileSync(FILE,'utf8'));
 if(data.schema!=='oracle-readonly-snapshot-v1'||!['operational','healthy','ready','degraded','unavailable','unknown','ok'].includes(data.grid_status))throw Error('snapshot_schema');
 const age=Date.now()-Date.parse(data.generated_at);
 if(!Number.isFinite(age)||age<0)throw Error('timestamp_invalid');
 const counts={};
 for(const k of ['queued','running','completed','failed','deferred','verified','cancelled','leased','expired','done','digest_verified','review_required']) {
   const n=data.queue_counts?.[k];
   if(Number.isSafeInteger(n)&&n>=0)counts[k]=n;
 }
 return {schema:data.schema,generated_at:data.generated_at,fresh:age<=TTL&&data.fresh===true,
   age_seconds:Math.floor(age/1000),grid_status:data.grid_status,queue_counts:counts,
   local_model_count:Number.isSafeInteger(data.local_model_count)?data.local_model_count:0,
   onnx_search_qualified:data.onnx_search_qualified===true,onnx_intent_qualified:data.onnx_intent_qualified===true,
   muse_downloaded:data.muse_downloaded===true,muse_qualified:data.muse_qualified===true,
   codex_qualified:data.codex_qualified===true,claude_installed:data.claude_installed===true,claude_plan_ready:data.claude_plan_ready===true,claude_smoke_passed:data.claude_smoke_passed===true,external_calls:0,production_dispatch:false,transport:'static_readonly_snapshot'};
}
function plan(kind){
 if(!KINDS.includes(kind))throw Error('unknown_kind');
 const steps=kind==='grid_status'?['Check age of last coordinator snapshot','Report aggregate state; if stale request a fresh snapshot']:
 kind==='llapi_candidate_plan'?['Review authorized repository and exact branch','Fetch upstream only in isolated candidate worktree','Stop on conflicts; compile and independently validate','Return evidence for review; do not merge automatically']:
 ['Check enrolled nodes and resource guard','Use only already-reviewed synthetic GRID probes','Collect verified receipts for human review'];
 return {kind,steps,review_required:true,scheduled:false,executed:false,cloud_calls:0};
}
function ok(id,result){return {jsonrpc:'2.0',id,result}}
function error(id,code,message){return {jsonrpc:'2.0',id,error:{code,message}}}
let initialized=false,ready=false;
function handle(msg){
 if(!msg||msg.jsonrpc!=='2.0'||typeof msg.method!=='string')return error(null,-32600,'Invalid request');
 const {id,method}=msg, p=msg.params??{};
 if(method==='notifications/initialized'&&!Object.hasOwn(msg,'id')){ready=initialized;return null;}
 if(!Object.hasOwn(msg,'id'))return null;
 if(!['number','string'].includes(typeof id)||!p||typeof p!=='object'||Array.isArray(p))return error(null,-32602,'Invalid params');
 if(method==='initialize'){
   if(initialized||typeof p.protocolVersion!=='string')return error(id,-32600,'Initialize once');
   initialized=true;
   return ok(id,{protocolVersion:VERSIONS.includes(p.protocolVersion)?p.protocolVersion:VERSIONS[0],capabilities:{tools:{listChanged:false}},serverInfo:{name:'oracle-snapshot-readonly',version:'1.0'}});
 }
 if(method==='ping')return ok(id,{});
 if(!ready)return error(id,-32600,'Initialize first');
 if(method==='tools/list')return ok(id,{tools});
 if(method==='tools/call'){
   try{
     const args=p.arguments??{};
     if(!args||typeof args!=='object'||Array.isArray(args))throw Error('arguments');
     let output;
     if(p.name==='oracle_status_snapshot'&&Object.keys(args).length===0)output=snapshot();
     else if(p.name==='oracle_routine_plan'&&Object.keys(args).length===1&&typeof args.kind==='string')output=plan(args.kind);
     else throw Error('not_allowed');
     return ok(id,{content:[{type:'text',text:JSON.stringify(output)}],isError:false});
   }catch(e){return ok(id,{content:[{type:'text',text:'Blocked: '+String(e.message).slice(0,80)}],isError:true});}
 }
 return error(id,-32601,'Method not found');
}
const rl=readline.createInterface({input:process.stdin,crlfDelay:Infinity});
rl.on('line',line=>{
 if(Buffer.byteLength(line)>LIMIT){rl.close();process.exitCode=2;return;}
 try{const r=handle(JSON.parse(line));if(r)process.stdout.write(JSON.stringify(r)+'\n');}
 catch(e){process.stdout.write(JSON.stringify(error(null,-32700,'Parse error'))+'\n');}
});
