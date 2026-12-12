import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/features/ai/agentRunLifecycle.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {AgentObservationError,observeAgentRun}=await import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));
const initial={id:'run',state:'running',reply:{message:'',tools:[],proposals:[],analysis_jobs:[{id:'saved-analysis'}]}};
test('transient reads retry within a bound, permanent errors and abort do not retry',async()=>{
 let reads=0;const progress=[];
 const result=await observeAgentRun(initial,new AbortController().signal,r=>progress.push(r),{read:async()=>{if(++reads<3)throw Error('gateway');return {...initial,state:'completed'};},delay:async()=>{},retryable:()=>true});
 assert.equal(reads,3);assert.equal(progress[0].analysis_jobs[0].id,'saved-analysis');assert.equal(result.run_id,'run');
 reads=0;
 await assert.rejects(observeAgentRun(initial,new AbortController().signal,()=>{},{read:async()=>{reads++;throw Error('forbidden');},delay:async()=>{},retryable:()=>false}),/forbidden/);assert.equal(reads,1);
 const c=new AbortController();reads=0;
 await assert.rejects(observeAgentRun(initial,c.signal,()=>{},{read:async()=>{reads++;c.abort(Error('stop'));throw Error('gateway');},delay:async()=>{},retryable:()=>true}),/stop/);assert.equal(reads,1);
 reads=0;
 await assert.rejects(observeAgentRun(initial,new AbortController().signal,()=>{},{read:async()=>{reads++;throw Error('offline');},delay:async()=>{},retryable:()=>true}),error=>error instanceof AgentObservationError&&error.reply.run_id==='run'&&error.reply.analysis_jobs[0].id==='saved-analysis'&&error.reply.observation_lost===true);assert.equal(reads,3);
});
test('paused and cancelled runs retain completed evidence instead of becoming generic errors',async()=>{
 for(const state of ['paused','cancelled']){
  const result=await observeAgentRun({...initial,state,error:'Interrupted'},new AbortController().signal,()=>{},{read:async()=>{throw Error('must not poll');},delay:async()=>{},retryable:()=>true});
  assert.equal(result.task_state,state);assert.equal(result.analysis_jobs[0].id,'saved-analysis');assert.equal(result.task_error,'Interrupted');
 }
});
test('unchanged polls do not announce a new response or replace the transcript repeatedly',async()=>{
 let reads=0;const changes=[];
 await observeAgentRun(initial,new AbortController().signal,reply=>changes.push(reply),{read:async()=>({...initial,state:++reads<3?'running':'completed'}),delay:async()=>{},retryable:()=>false});
 assert.equal(reads,3);assert.equal(changes.length,1);
});

test('long-running runs remain observable until a terminal state',async()=>{
 let reads=0;
 const result=await observeAgentRun(initial,new AbortController().signal,()=>{},{read:async()=>({...initial,state:++reads<1200?'running':'completed'}),delay:async()=>{},retryable:()=>false});
 assert.equal(reads,1200);assert.equal(result.run_id,'run');
});
