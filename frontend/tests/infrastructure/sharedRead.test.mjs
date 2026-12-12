import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/lib/async/sharedRead.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {SharedRead}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);

test('concurrent saved-run projections share a request but completed values are not cached',async()=>{
 const pool=new SharedRead();let calls=0,complete;
 const load=()=>{calls++;return new Promise(resolve=>{complete=resolve;});};
 const first=pool.read('run:1',load,new AbortController().signal),second=pool.read('run:1',load,new AbortController().signal);
 await Promise.resolve();assert.equal(calls,1);const value={result:'original'};complete(value);
 assert.equal(await first,value);assert.equal(await second,value);
 assert.deepEqual(await pool.read('run:1',async()=>{calls++;return {result:'fresh'};},new AbortController().signal),{result:'fresh'});
 assert.equal(calls,2);
});

test('an abandoned widget cannot cancel another widget reading the same saved run',async()=>{
 const pool=new SharedRead();let complete,upstream;
 const load=signal=>{upstream=signal;return new Promise(resolve=>{complete=resolve;});};
 const one=new AbortController(),two=new AbortController();
 const first=pool.read('run:1',load,one.signal),second=pool.read('run:1',load,two.signal);
 const rejected=assert.rejects(first,{name:'AbortError'});
 await Promise.resolve();one.abort();await rejected;assert.equal(upstream.aborted,false);
 complete(42);assert.equal(await second,42);
});

test('last-reader cancellation aborts upstream and a late old result cannot replace a new request',async()=>{
 const pool=new SharedRead();let late,oldSignal;
 const controller=new AbortController();
 const abandoned=pool.read('run:1',signal=>{oldSignal=signal;return new Promise(resolve=>{late=resolve;});},controller.signal);
 const rejected=assert.rejects(abandoned,{name:'AbortError'});
 await Promise.resolve();controller.abort();await rejected;assert.equal(oldSignal.aborted,true);
 let finish;const fresh=pool.read('run:1',()=>new Promise(resolve=>{finish=resolve;}),new AbortController().signal);
 await Promise.resolve();late('obsolete');await Promise.resolve();
 const subscriber=pool.read('run:1',()=>{throw Error('fresh request must remain shared');},new AbortController().signal);
 finish('fresh');assert.equal(await fresh,'fresh');assert.equal(await subscriber,'fresh');
});

test('permission scopes and shared-widget projection keys never share requests',async()=>{
 const a=new SharedRead(),b=new SharedRead();let calls=0;
 const load=async()=>++calls;
 assert.deepEqual(await Promise.all([a.read('shared:A',load,new AbortController().signal),a.read('shared:B',load,new AbortController().signal),b.read('shared:A',load,new AbortController().signal)]),[1,2,3]);
});

test('failures are retried and pre-aborted callers never submit work',async()=>{
 const pool=new SharedRead();let calls=0;
 await assert.rejects(pool.read('run:1',async()=>{calls++;throw Error('temporary');},new AbortController().signal),/temporary/);
 assert.equal(await pool.read('run:1',async()=>{calls++;return 42;},new AbortController().signal),42);
 const controller=new AbortController();controller.abort();
 assert.throws(()=>pool.read('run:2',async()=>{calls++;},controller.signal),{name:'AbortError'});
 assert.equal(calls,2);
});
