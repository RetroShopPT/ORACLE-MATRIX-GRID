#!/usr/bin/env node
'use strict';
// Dedicated, deterministic, no-tools OpenMausBot routine service.
// Refuse to start without an unprivileged, network-isolated, read-only container.
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),http=require('node:http'),crypto=require('node:crypto'),{spawn,spawnSync}=require('node:child_process');
const RO='/oracle-readonly',DATA='/data/.openmausbot',CLI='/app/dist-server/openmausbot.js',PORT=18781,MODEL='oracle-grid-status',INSTANCE='oracle-grid-readonly';
const BASE='http://127.0.0.1:8799',MAX=65536,TTL=900000;
function insist(x,m){if(!x)throw Error(m)}
function confinement(){
 insist(process.getuid()>0,'root_forbidden');
 const interfaces=Object.values(os.networkInterfaces()).flat();
 insist(interfaces.every(i=>i.internal),'non_loopback_network');
 const s=fs.readFileSync('/proc/self/status','utf8');
 insist(/^NoNewPrivs:\s+1$/m.test(s)&&/^CapEff:\s+0+$/m.test(s)&&/^Seccomp:\s+2$/m.test(s),'security_profile_missing');
 insist(!fs.existsSync('/var/run/docker.sock'),'docker_socket_forbidden');
 let ro=false;try{fs.accessSync(RO,fs.constants.W_OK)}catch{ro=true}
 insist(ro,'readonly_mount_required');
}
function snapshot(){
 const f=path.join(RO,'oracle-snapshot.json'),st=fs.lstatSync(f);
 insist(st.isFile()&&!st.isSymbolicLink()&&st.size<=16384,'snapshot_bounds');
 const x=JSON.parse(fs.readFileSync(f,'utf8'));
 insist(x.schema==='oracle-readonly-snapshot-v1','schema');
 const age=Date.now()-Date.parse(x.generated_at);
 let fresh=Number.isFinite(age)&&age>=0&&age<=TTL&&x.fresh===true;
 const health=['operational','healthy','ready','degraded','unavailable','unknown','ok'].includes(x.grid_status)?x.grid_status:'unknown';
 const counts={};for(const k of ['queued','running','done','completed','failed','expired','digest_verified','review_required'])if(Number.isSafeInteger(x.queue_counts?.[k])&&x.queue_counts[k]>=0)counts[k]=x.queue_counts[k];
 if(!fresh)return '[Oracle GRID — snapshot desatualizado] Atualização necessária; nenhuma tarefa é submetida. APIs externas: 0.';
 return '[Oracle GRID — consulta de estado, sem inferência] Estado: '+health+'; fila: '+JSON.stringify(counts)+'; ONNX pesquisa: '+(x.onnx_search_qualified===true)+'; Glimmer aprovado: '+(x.muse_qualified===true)+'; Codex ChatGPT validado: '+(x.codex_qualified===true)+'; Claude Code teste aprovado: '+(x.claude_smoke_passed===true)+'. Nenhuma tarefa de produção submetida; APIs externas: 0.';
}
function main(){
 confinement();fs.mkdirSync(DATA,{recursive:true,mode:0o700});
 const configPath=path.join(DATA,'config.json'),receipt=path.join(DATA,'oracle-ready.json');
 fs.writeFileSync(receipt,JSON.stringify({status:'starting',scope:'read-only status snapshot',external_calls:0,production_dispatch:false,verified_at:new Date().toISOString()}),{mode:0o600});
 let token;
 if(fs.existsSync(configPath)){
   const cfg=JSON.parse(fs.readFileSync(configPath,'utf8'));
   const instance=cfg.instances?.[INSTANCE];token=instance?.environment?.ORACLE_READONLY_KEY;
   insist(typeof token==='string'&&token.length===64&&/^[a-f0-9]+$/.test(token)&&instance?.driver==='openai-compat'&&instance?.config?.tools===false&&instance?.config?.url==='http://127.0.0.1:'+PORT+'/v1'&&instance?.config?.model===MODEL&&Object.keys(cfg.instances).length===1,'unexpected_config');
 } else {
   token=crypto.randomBytes(32).toString('hex');
   const cfg={instances:{[INSTANCE]:{driver:'openai-compat',displayName:'Oracle GRID read-only',environment:{ORACLE_READONLY_KEY:token},config:{url:'http://127.0.0.1:'+PORT+'/v1',apiKeyEnv:'ORACLE_READONLY_KEY',model:MODEL,tools:false}}},features:{claudeUserMcp:false}};
   fs.writeFileSync(configPath,JSON.stringify(cfg,null,2),{mode:0o600,flag:'wx'});
 }
 const calls=[];
 function reply(res,code,value){res.writeHead(code,{'Content-Type':'application/json'});res.end(JSON.stringify(value))}
 const provider=http.createServer((req,res)=>{
   const key=Buffer.from(req.headers.authorization||''),expected=Buffer.from('Bearer '+token);
   if(key.length!==expected.length||!crypto.timingSafeEqual(key,expected))return reply(res,401,{error:'unauthorized'});
   if(req.method==='GET'&&req.url==='/v1/models')return reply(res,200,{object:'list',data:[{id:MODEL,object:'model',owned_by:'oracle-local'}]});
   if(req.method!=='POST'||req.url!=='/v1/chat/completions')return reply(res,404,{error:'not_found'});
   let chunks=[],n=0;req.on('data',b=>{n+=b.length;if(n>MAX){req.destroy();return}chunks.push(b)});
   req.on('end',()=>{try{
     const obj=JSON.parse(Buffer.concat(chunks).toString('utf8'));
     insist(obj.model===MODEL&&!obj.tools?.length&&!obj.functions?.length&&(!obj.tool_choice||obj.tool_choice==='none')&&Array.isArray(obj.messages)&&obj.messages.length<=32,'blocked_request');
     // Ignore all prompt text; no model, commands, secrets, or trust in agent output.
     let text;try{text=snapshot()}catch{text='[Oracle GRID — snapshot indisponível] Nenhuma tarefa submetida. APIs externas: 0.'}
     calls.push(Date.now());if(calls.length>100)calls.shift();
     const id='oracle-readonly-'+crypto.randomUUID(),created=Math.floor(Date.now()/1000);
     if(obj.stream===true){
       res.writeHead(200,{'Content-Type':'text/event-stream','Cache-Control':'no-cache'});
       for(const choices of [[{index:0,delta:{role:'assistant'},finish_reason:null}],[{index:0,delta:{content:text},finish_reason:null}],[{index:0,delta:{},finish_reason:'stop'}]])res.write('data: '+JSON.stringify({id,object:'chat.completion.chunk',created,model:MODEL,choices})+'\n\n');
       res.end('data: [DONE]\n\n');
     }else reply(res,200,{id,object:'chat.completion',created,model:MODEL,choices:[{index:0,message:{role:'assistant',content:text},finish_reason:'stop'}]});
     console.log('ORACLE_READONLY_COMPLETION',text.includes('desatualizado')?'stale':text.includes('indisponível')?'unavailable':'fresh','external_calls=0');
   }catch{reply(res,400,{error:'blocked_request'})}});
 });
 provider.requestTimeout=10000;
 const args=[CLI,'serve','--local','--no-open','--no-pair','--port','8799','--data-dir',DATA];
 let child=null,stopping=false;function stop(code){if(stopping)return;stopping=true;provider.close();if(child&&!child.killed)child.kill('SIGTERM');setTimeout(()=>process.exit(code),1500).unref()}
 process.on('SIGTERM',()=>stop(0));process.on('SIGINT',()=>stop(0));
 const cli=(argv,timeout=30000)=>new Promise(resolve=>{
   const p=spawn(process.execPath,[CLI,...argv,'--url',BASE,'--json'],{stdio:['ignore','pipe','pipe']});
   let out='',done=false;const finish=(status)=>{if(done)return;done=true;clearTimeout(timer);resolve({status,stdout:out})};
   const timer=setTimeout(()=>{p.kill('SIGTERM');finish(124)},timeout);
   p.stdout.on('data',x=>{out+=x.toString();if(out.length>1048576){p.kill('SIGTERM');finish(125)}});
   p.stderr.resume();p.on('error',()=>finish(126));p.on('exit',code=>finish(code));
 });
 provider.listen(PORT,'127.0.0.1',async()=>{
   child=spawn(process.execPath,args,{stdio:['ignore','inherit','inherit'],env:{...process.env,HOME:'/data',OMB_DATA_DIR:DATA,OMB_PORT:'8799'}});
   child.on('exit',code=>{if(!stopping)stop(code||1)});
   try{
     let ready=false;
     for(let i=0;i<45;i++){try{const r=await fetch(BASE+'/api/health',{signal:AbortSignal.timeout(1000)});if(r.ok){ready=true;break}}catch{}await new Promise(r=>setTimeout(r,1000))}
     insist(ready,'app_health');console.log('OPENMAUS_CONTAINER_HEALTH_PASS');
     let doctorReady=false;
     for(let attempt=1;attempt<=6;attempt++){
       const doctor=await cli(['doctor'],10000);
       if(doctor.status===0){doctorReady=true;break}
       console.log('OPENMAUS_DOCTOR_RETRY',attempt);
       await new Promise(r=>setTimeout(r,3000));
     }
     insist(doctorReady,'doctor_failed');
     const models=await cli(['models',INSTANCE]);insist(models.status===0&&models.stdout.includes(MODEL),'model_missing');
     const spec={version:1,teams:[{name:'Oracle GRID Read Only',prune:false}],bots:[{name:'Oracle Monitor',team:'Oracle GRID Read Only',model:INSTANCE+'/'+MODEL,approval:'ask',computer:'off',browser:false}],routines:[{name:'Monitor GRID status',bot:'Oracle Monitor',schedule:{type:'cron',expression:'*/15 * * * *',timeZone:'Europe/Lisbon'},prompt:'estado do GRID',enabled:true,overlap:'skip',sameConversation:false,runOn:'maus',timeoutMinutes:5}]};
     const file=path.join(DATA,'oracle-team.json');fs.writeFileSync(file,JSON.stringify(spec,null,2),{mode:0o600});
     const dry=await cli(['team','apply',file,'--dry-run']);insist(dry.status===0,'routine_dry_run');
     const apply=await cli(['team','apply',file]);insist(apply.status===0,'routine_apply');
     console.log('OPENMAUS_READONLY_ROUTINE_CONFIGURED');
     const run=await cli(['run','Oracle Monitor','estado do GRID','--wait','turn','--timeout','30s','--on-input','stop','--on-timeout','stop'],45000);
     insist(run.status===0&&run.stdout.includes('Oracle GRID'),'manual_turn_failed');
     const hist=await cli(['threads','list','Oracle Monitor']);insist(hist.status===0,'history_failed');
     console.log('OPENMAUS_READONLY_MANUAL_TURN_AND_HISTORY_PASS; routine every 15m; no tools; no host writes; external_calls=0');
     fs.writeFileSync(receipt,JSON.stringify({status:'passed',routine:'*/15 * * * *',scope:'read-only status snapshot',external_calls:0,production_dispatch:false,verified_at:new Date().toISOString()}),{mode:0o600});
   }catch(e){fs.writeFileSync(receipt,JSON.stringify({status:'deferred',scope:'read-only status snapshot',external_calls:0,production_dispatch:false,verified_at:new Date().toISOString()}),{mode:0o600});console.error('OPENMAUS_READONLY_DEFERRED',String(e.message).slice(0,100));stop(1)}
 });
}
try{main()}catch(e){console.error('CONFINEMENT_DEFERRED',String(e.message).slice(0,100));process.exit(1)}
