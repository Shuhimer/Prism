import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/features/dashboards/exportReadiness.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext}}).outputText;
const {waitForDashboardReady}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
function target(state={}){return {isConnected:true,querySelector:selector=>selector.includes('role')?state.error:state.pending,querySelectorAll:selector=>selector==='img'?state.images||[]:state.deferred||[]};}
test('ready waits for stable content instead of accepting its first frame',async()=>{
 let checks=0;await waitForDashboardReady(target(),()=>checks++);assert.ok(checks>=3);
});
test('pending widgets cannot export until they finish',async()=>{
 const state={pending:true};let finished=false;const ready=waitForDashboardReady(target(state),()=>{}).then(()=>{finished=true;});
 await new Promise(resolve=>setTimeout(resolve,100));assert.equal(finished,false);state.pending=false;await ready;assert.equal(finished,true);
});
test('scope changes cancel an in-progress export',async()=>{
 let current=true;const ready=waitForDashboardReady(target({pending:true}),()=>{if(!current)throw new Error('Changed scope');});current=false;await assert.rejects(ready,/Changed scope/);
});
test('widget errors and broken images cannot be mistaken for ready content',async()=>{
 await assert.rejects(waitForDashboardReady(target({error:{}}),()=>{}),/widget errors/);
 await assert.rejects(waitForDashboardReady(target({images:[{complete:true,naturalWidth:0}]}),()=>{}),/image could not load/);
});
test('a detached dashboard cannot finish exporting',async()=>{
 const node=target();node.isConnected=false;await assert.rejects(waitForDashboardReady(node,()=>{}),/dashboard changed/);
});
test('a stalled widget has a bounded, actionable timeout',async()=>{
 await assert.rejects(waitForDashboardReady(target({pending:true}),()=>{},20),/still loading/);
});

test('export wakes deferred charts, including those arriving during API completion',async()=>{
 let wakes=0;const state={pending:true,deferred:[{dispatchEvent(event){assert.equal(event.type,'prism-render-chart');wakes++;state.pending=false;state.deferred=[];}}]};
 await waitForDashboardReady(target(state),()=>{});assert.equal(wakes,1);
});
