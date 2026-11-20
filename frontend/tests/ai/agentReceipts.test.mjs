import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from 'typescript';
const source=await readFile(new URL('../../src/features/ai/agentReceipts.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext}}).outputText;
const {canApplyAgentReply,refreshAgentServices,acknowledgeAgentActions}=await import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));
test('refresh failure preserves the saved receipt without replaying a service change',async()=>{
 const reply={service_changes:['profile.update'],proposals:[]};let refresh=0;
 await refreshAgentServices(reply,async operations=>{refresh++;assert.deepEqual(operations,['profile.update']);throw Error('offline');});
 assert.equal(reply.ui_refresh_error,true);assert.deepEqual(reply.service_changes,['profile.update']);assert.equal(refresh,1);
 await refreshAgentServices(reply,async()=>{refresh++;});
 assert.equal(reply.ui_refresh_error,undefined);assert.equal(refresh,2);
});
test('ack failure preserves applied state and only acknowledges applied execution IDs',async()=>{
 const proposal={application_id:'saved-chart',execution:'apply',applied:true};
 const reply={run_id:'run',proposals:[proposal,{application_id:'draft'},{application_id:'failed',execution:'apply',application_error:'blocked'}]};
 let calls=0;
 await acknowledgeAgentActions(reply,async(id,ids)=>{calls++;assert.equal(id,'run');assert.deepEqual(ids,['saved-chart']);throw Error('offline');});
 assert.equal(reply.application_ack_error,true);assert.equal(proposal.applied,true);assert.equal(calls,1);
 await acknowledgeAgentActions(reply,async()=>{});assert.equal(reply.application_ack_error,undefined);
 await acknowledgeAgentActions({proposals:[]},async()=>{throw Error('must not call');});
});
test('stopped or unobserved tasks cannot apply or acknowledge pending proposals',async()=>{
 for(const state of [{task_state:'paused'},{task_state:'cancelled'},{observation_lost:true}]){
  const reply={...state,run_id:'run',proposals:[{application_id:'p',execution:'apply',applied:true}]};
  assert.equal(canApplyAgentReply(reply,false,'chart'),false);assert.equal(canApplyAgentReply(reply,false,'app_action'),false);
  await acknowledgeAgentActions(reply,async()=>{throw Error('must not acknowledge');});
 }
 assert.equal(canApplyAgentReply({proposals:[]},true,'app_action'),true);
 assert.equal(canApplyAgentReply({proposals:[]},true,'chart'),false);
 assert.equal(canApplyAgentReply({proposals:[]},false,'chart'),true);
});

test('server-confirmed dashboard IDs survive the client acknowledgement',async()=>{
 const reply={run_id:'r',proposals:[{applied:true,execution:'apply',application_id:'p'}]};
 const assets=[{id:'agent-p',kind:'dashboard',revision:1}];
 await acknowledgeAgentActions(reply,async()=>({reply:{applied_assets:assets}}));
 assert.deepEqual(reply.applied_assets,assets);
});
