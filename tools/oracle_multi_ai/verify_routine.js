'use strict';
// A bounded temporary cron acceptance test. Restore original spec even on failure.
const fs=require('node:fs'),{spawnSync}=require('node:child_process');
const CLI='/app/dist-server/openmausbot.js',base='http://127.0.0.1:8799',file='/data/.openmausbot/oracle-team.json',tmp='/data/.openmausbot/oracle-team-test.json';
function cli(args){return spawnSync(process.execPath,[CLI,...args,'--url',base,'--json'],{encoding:'utf8',timeout:20000,maxBuffer:1048576})}
function count(){let r=cli(['threads','list','Oracle Monitor']);if(r.status!==0)throw Error('history');let a=JSON.parse(r.stdout).threads;if(!Array.isArray(a))throw Error('history_schema');return a.length}
(async()=>{
  const orig=JSON.parse(fs.readFileSync(file,'utf8'));if(orig.routines?.[0]?.schedule?.expression!=='*/15 * * * *')throw Error('unexpected_schedule');
  const spec=JSON.parse(JSON.stringify(orig));spec.routines[0].schedule.expression='* * * * *';
  fs.writeFileSync(tmp,JSON.stringify(spec),{mode:0o600});let success=false;
  try{
    const before=count();const dry=cli(['team','apply',tmp,'--dry-run']);if(dry.status!==0)throw Error('dry');
    const apply=cli(['team','apply',tmp]);if(apply.status!==0)throw Error('apply');
    const deadline=Date.now()+85000;
    while(Date.now()<deadline){await new Promise(r=>setTimeout(r,5000));if(count()>before){
      const m=cli(['messages','Oracle Monitor']);if(m.status===0&&m.stdout.includes('Oracle GRID')){success=true;break}
    }}
    console.log('AUTONOMOUS_ROUTINE_HISTORY_VERIFIED',success);
  }finally{
    const r=cli(['team','apply',file]);console.log('RESTORE_15_MINUTE_SCHEDULE',r.status===0);
    if(fs.existsSync(tmp))fs.unlinkSync(tmp);
    if(r.status!==0)throw Error('restore_failed');
  }
  process.exitCode=success?0:2;
})().catch(e=>{console.error('ROUTINE_TEST_DEFERRED',e.message);process.exitCode=1});
