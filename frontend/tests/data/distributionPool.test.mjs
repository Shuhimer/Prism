import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
async function load(path){const source=await readFile(new URL(path,import.meta.url),'utf8');const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;return import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);}
const {DistributionPool}=await load('../../src/features/datasets/distributionPool.ts');
const {distributionWindow}=await load('../../src/features/datasets/distributionWindow.ts');
const tick=()=>new Promise(resolve=>setTimeout(resolve,5));
test('window reaches the final column without rendering the full schema',()=>{
 const first=distributionWindow(10000,0,480),last=distributionWindow(10000,9999*96,480);
 assert.equal(first.first,0);assert.equal(first.end,5);assert.ok(first.stop-first.start<10);
 assert.equal(last.stop,10000);assert.ok(last.stop-last.start<10);
 assert.deepEqual(distributionWindow(0,999,480),{first:0,end:0,start:0,stop:0});
});
test('only requested columns load, repeated selection shares results and concurrency stays bounded',async()=>{
 const calls=[],pending=[];let changes=0;
 const pool=new DistributionPool((key,signal)=>{calls.push(key);return new Promise(resolve=>pending.push({key,signal,resolve}));},()=>changes++,2,4,0);
 pool.setWanted(['selected','a','a','b']);await tick();assert.deepEqual(calls,['selected','a']);
 pending[0].resolve({count:4});await tick();assert.deepEqual(calls,['selected','a','b']);
 pending[1].resolve({count:8});pending[2].resolve({count:9});await tick();
 pool.setWanted(['a','selected']);await tick();assert.equal(calls.length,3);assert.deepEqual(pool.get('selected'),{value:{count:4}});assert.ok(changes>=3);pool.dispose();
});
test('invisible work is aborted and stale completions cannot overwrite the visible version',async()=>{
 const pending=[];let changes=0;
 const pool=new DistributionPool((key,signal)=>new Promise(resolve=>pending.push({key,signal,resolve})),()=>changes++,1,3,0);
 pool.setWanted(['old']);await tick();pool.setWanted(['new']);await tick();assert.equal(pending[0].signal.aborted,true);
 pending[0].resolve('stale');pending[1].resolve('fresh');await tick();assert.equal(pool.get('old'),undefined);assert.equal(pool.get('new').value,'fresh');
 pool.setWanted(['last']);await tick();pool.dispose();const count=changes;pending[2].resolve('disposed');await tick();assert.equal(changes,count);assert.equal(pool.size,0);
});
test('errors wait for explicit retry and completed entries stay within the cache budget',async()=>{
 let count=0;const pool=new DistributionPool(async key=>{count++;if(key==='bad'&&count===1)throw Error('offline');return key;},()=>{},1,3,0);
 pool.setWanted(['bad']);await tick();await tick();assert.equal(pool.get('bad').error,true);
 pool.setWanted(['bad']);await tick();assert.equal(count,1);pool.retry('bad');await tick();await tick();assert.equal(pool.get('bad').value,'bad');
 for(const key of ['a','b','c','d','e']){pool.setWanted([key]);await tick();await tick();}
 assert.ok(pool.size<=3);assert.equal(pool.get('bad'),undefined);assert.equal(pool.get('e').value,'e');pool.dispose();
});

test('partially visible final row is included without requesting overscan rows',()=>{
 const window=distributionWindow(300,95,480);
 assert.equal(window.first,0);
 assert.equal(window.end,6);
 assert.equal(distributionWindow(300,96,480).end,6);
});
