'use strict';
const assert=require('node:assert/strict');
const path=require('node:path');
const {spawnSync}=require('node:child_process');
const requests=[
 {jsonrpc:'2.0',id:1,method:'initialize',params:{protocolVersion:'2025-11-25'}},
 {jsonrpc:'2.0',method:'notifications/initialized'},
 {jsonrpc:'2.0',id:2,method:'tools/list'},
 {jsonrpc:'2.0',id:3,method:'tools/call',params:{name:'oracle_status_snapshot',arguments:{}}},
 {jsonrpc:'2.0',id:4,method:'tools/call',params:{name:'oracle_routine_plan',arguments:{kind:'llapi_candidate_plan'}}},
 {jsonrpc:'2.0',id:5,method:'tools/call',params:{name:'shell',arguments:{}}}
];
const p=spawnSync(process.execPath,[path.join(__dirname,'openmaus_snapshot_mcp.js')],{input:requests.map(x=>JSON.stringify(x)).join('\n')+'\n',encoding:'utf8',timeout:8000,maxBuffer:16384,windowsHide:true});
assert.equal(p.status,0);
const rows=Object.fromEntries(p.stdout.trim().split('\n').map(l=>{const x=JSON.parse(l);return [x.id,x]}));
assert.equal(rows[1].result.serverInfo.name,'oracle-snapshot-readonly');
assert.equal(rows[2].result.tools.length,2);
assert.equal(rows[3].result.isError,false);
const s=JSON.parse(rows[3].result.content[0].text);
assert.equal(s.fresh,true);
assert.equal(s.external_calls,0);
assert.equal(s.production_dispatch,false);
assert.equal(s.onnx_search_qualified,true);
const plan=JSON.parse(rows[4].result.content[0].text);
assert.equal(plan.executed,false);assert.equal(plan.scheduled,false);assert.equal(plan.review_required,true);
assert.equal(rows[5].result.isError,true);
console.log('SNAPSHOT_MCP_PASS; read-only; age_seconds='+s.age_seconds+'; external_calls=0');
