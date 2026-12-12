import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/lib/async/visiblePolling.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext}}).outputText;
const {startVisiblePolling}=await import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));
const tick=()=>new Promise(resolve=>setTimeout(resolve,15));
test('slow polls do not overlap; background pauses, return refreshes, cleanup aborts',async()=>{
 const visibility=new EventTarget();visibility.hidden=false;
 let resolve,calls=0,signal;
 const poll=startVisiblePolling(s=>{calls++;signal=s;return new Promise(done=>resolve=done);},5,()=>assert.fail('unexpected error'),visibility);
 try {
  await tick();assert.equal(calls,1);await poll.refresh();assert.equal(calls,1);
  visibility.hidden=true;resolve();await tick();assert.equal(calls,1);
  visibility.hidden=false;visibility.dispatchEvent(new Event('visibilitychange'));assert.equal(calls,2);
  poll.stop();assert.ok(signal.aborted);resolve();await tick();assert.equal(calls,2);
 }finally{poll.stop();}
});
test('errors are reported and later refresh can recover',async()=>{
 const visibility=new EventTarget();visibility.hidden=false;const errors=[];let calls=0;
 const poll=startVisiblePolling(async()=>{if(++calls===1)throw Error('offline');},10000,error=>errors.push(error.message),visibility);
 try {await tick();await poll.refresh();assert.deepEqual(errors,['offline']);assert.equal(calls,2);}finally{poll.stop();}
});
