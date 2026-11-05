import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from 'typescript';
const source=await readFile(new URL('../../src/features/ai/agentWorkflow.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {runAgentWorkflow}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
const initial={message:'Analyze and build a dashboard',context:{page:'builder'},history:[],apply_changes:true};
const reply={message:'done',tools:[],proposals:[]};
test('waits for real child IDs and resumes original goal before final application',async()=>{
 const requests=[],waited=[],progress=[];
 const result=await runAgentWorkflow(initial,{ensureCurrent(){},progress:r=>progress.push(r),wait:async id=>waited.push(id),request:async body=>{
 requests.push(body);return requests.length===1?{...reply,analysis_jobs:[{id:'actual-job'}],continuation:{job_ids:['actual-job'],round:1}}:{...reply,proposals:[{type:'dashboard'}]};}});
 assert.deepEqual(waited,['actual-job']);assert.equal(requests[1].message,initial.message);assert.deepEqual(requests[1].context.analysis_job_ids,['actual-job']);assert.equal(progress.length,1);assert.equal(result.analysis_jobs[0].id,'actual-job');assert.equal(result.proposals[0].type,'dashboard');
});
test('context change after waiting stops continuation',async()=>{
 let changed=false,calls=0;
 await assert.rejects(runAgentWorkflow(initial,{ensureCurrent(){if(changed)throw Error('screen changed');},progress(){},wait:async()=>{changed=true;},request:async()=>{calls++;return {...reply,analysis_jobs:[{id:'job'}],continuation:{job_ids:['job'],round:1}};}}),/screen changed/);assert.equal(calls,1);
});
test('unknown job and repeated analysis loops cannot trigger unbounded waits',async()=>{
 for(const unknown of [true,false]){let calls=0,waits=0;await assert.rejects(runAgentWorkflow(initial,{ensureCurrent(){},progress(){},wait:async()=>{waits++;},request:async()=>{calls++;return {...reply,analysis_jobs:[{id:'job'}],continuation:{job_ids:[unknown?'foreign':'job'],round:calls}};}}),/limit/);assert.equal(calls,unknown?1:4);assert.equal(waits,unknown?0:3);}
});
test('retains public plans and verified evidence across analysis continuation and live polling',async()=>{
 const seen=[],live=[];let round=0;
 const first={id:'plan',phase:'plan',summary:'Plan',steps:['Inspect','Analyze','Build']};
 const second={id:'verified',phase:'verified',summary:'Result checked'};
 const result=await runAgentWorkflow(initial,{ensureCurrent(){},progress(){},liveProgress:e=>live.push(e),wait:async()=>{},request:async(body,onProgress)=>{
   seen.push(body);onProgress([round?second:first]);
   return round++?{...reply,progress:[second]}:{...reply,progress:[first],analysis_jobs:[{id:'job'}],continuation:{job_ids:['job'],round:1}};
 }});
 assert.deepEqual(result.progress,[first,second]);assert.deepEqual(live[1],[first,second]);
 assert.match(seen[1].history.at(-1).content,/Inspect/);
 assert.equal(seen[1].message,initial.message);
});

test('pins automatic selection across continuations and preserves explicit selection',async()=>{
 for(const selected of [undefined,'explicit-glm']){
  const requests=[];
  await runAgentWorkflow({...initial,model_id:selected},{ensureCurrent(){},progress(){},wait:async()=>{},request:async body=>{
   requests.push(body);
   return requests.length===1?{...reply,model_id:'auto-deepseek',analysis_jobs:[{id:'job'}],continuation:{job_ids:['job'],round:1}}:reply;
  }});
  assert.equal(requests[0].model_id,selected);
  assert.equal(requests[1].model_id,selected||'auto-deepseek');
 }
});
