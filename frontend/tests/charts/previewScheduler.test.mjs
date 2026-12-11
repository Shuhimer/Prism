import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';

const source=await readFile(new URL('../../src/features/charts/previewScheduler.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText.replace(/import .*?;\n/g,'');
let calls=[],handler=async()=>({results:[]}),workspace='w';
class ApiError extends Error {constructor(status){super('request failed');this.status=status;}}
const contract=await readFile(new URL('../../src/features/charts/builderContract.ts',import.meta.url),'utf8');
const contractJs=ts.transpileModule(contract,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {chartColumns}=await import('data:text/javascript;base64,'+Buffer.from(contractJs).toString('base64'));
globalThis.previewMocks={chartColumns,api:(...args)=>{calls.push(args);return handler(...args);},ApiError,post:body=>({method:'POST',body:JSON.stringify(body)}),selectedWorkspace:()=>workspace};
const module=await import('data:text/javascript;base64,'+Buffer.from('const {chartColumns,api,ApiError,post,selectedWorkspace}=globalThis.previewMocks;\n'+js).toString('base64'));
const dataset={id:'d',columns:['x','a','b','c','d','e'].map(name=>({name,numeric:true}))};
dataset.columns.push(...Array.from({length:24},(_,index)=>({name:String(index),numeric:true})));
const config=y=>({kind:'scatter',x:'x',y,point_mode:'sample',max_points:5000});
const request=(y,signal=new AbortController().signal,overrides={})=>{const c={...config(y),...overrides};return module.requestChartPreview(dataset,'v1',c,c,signal);};
const tick=()=>new Promise(resolve=>setTimeout(resolve,10));

test('groups visible scatter previews by scope, caps batches and preserves result order',async()=>{
 calls=[];handler=async(_url,init)=>{const charts=JSON.parse(init.body).charts;return charts?{results:charts.map(chart=>({value:{data:[chart.y]}}))}:{data:[JSON.parse(init.body).y]};};
 const values=await Promise.all(['a','b','c','d','e'].map(y=>request(y)));
 assert.deepEqual(values.map(value=>value.data[0]),['a','b','c','d','e']);
 assert.equal(calls.length,2);assert.equal(JSON.parse(calls[0][1].body).charts.length,4);
 assert.equal(JSON.parse(calls[1][1].body).preview_only,true);
 assert.match(calls[0][0],/chart-previews\?__workspace=w/);
});
test('keeps incompatible filters and workspace scopes separate',async()=>{
 calls=[];handler=async(_url,init)=>({data:[JSON.parse(init.body).y]});
 const one=request('a',undefined,{filter_column:'x',filter_value:'1'});workspace='other';const two=request('b');workspace='w';
 await Promise.all([one,two]);assert.equal(calls.length,2);assert.ok(calls.every(call=>call[0].includes('/chart?')));
});
test('cancelling one subscriber leaves its batch peers running',async()=>{
 calls=[];let complete;handler=(_url,init)=>new Promise(resolve=>{complete=()=>resolve({results:JSON.parse(init.body).charts.map(chart=>({value:{data:[chart.y]}}))});});
 const controller=new AbortController(),one=request('a',controller.signal),two=request('b');
 await tick();controller.abort();await assert.rejects(one,{name:'AbortError'});assert.equal(calls[0][1].signal.aborted,false);complete();assert.deepEqual((await two).data,['b']);
});
test('retries oversized batch individually and preserves item errors',async()=>{
 calls=[];handler=async(url,init)=>{if(url.includes('chart-previews'))throw new ApiError(413);const value=JSON.parse(init.body).y;if(value==='b')throw new Error('bad chart');return {data:[value]};};
 const results=await Promise.allSettled([request('a'),request('b')]);assert.equal(results[0].status,'fulfilled');assert.equal(results[1].reason.message,'bad chart');assert.equal(calls.length,3);assert.ok(calls.slice(1).every(call=>JSON.parse(call[1].body).preview_only));
});
test('keeps different X axes and relationship revisions out of shared batches',async()=>{
 calls=[];handler=async(_url,init)=>({data:[JSON.parse(init.body).y]});
 await Promise.all([request('a'),request('b',undefined,{x:'a'}),request('c',undefined,{relationship_revision:0})]);
 assert.equal(calls.length,3);assert.ok(calls.every(call=>call[0].includes('/chart?')));
});
test('default workspace is omitted and queued requests do not switch workspaces',async()=>{
 calls=[];workspace='';handler=async()=>({data:[]});await request('a');assert.equal(calls[0][0],'/datasets/d/chart');
 calls=[];const pending=request('a');workspace='w';await assert.rejects(pending,{name:'AbortError'});assert.equal(calls.length,0);
});
test('bounds batch retries and skips cancelled queued work',async()=>{
 calls=[];workspace='w';let active=0,maxActive=0;const pending=[];
 handler=(url,init)=>{
  active++;maxActive=Math.max(maxActive,active);
  return new Promise((resolve,reject)=>pending.push({url,init,finish:()=>{active--;url.includes('chart-previews')?reject(new ApiError(413)):resolve({data:[JSON.parse(init.body).y]});}}));
 };
 const controllers=Array.from({length:24},()=>new AbortController());
 const promises=controllers.map((controller,index)=>request(String(index),controller.signal));
 const results=Promise.allSettled(promises);
 await tick();assert.equal(calls.length,4);assert.equal(maxActive,4);
 // The last batches have not started; their cancelled subscribers must not be sent.
 controllers.slice(16).forEach(controller=>controller.abort());
 while(pending.length){
  pending.shift().finish();
  await tick();
 }
 const settled=await results;
 assert.equal(maxActive,4);
 assert.equal(settled.filter(result=>result.status==='fulfilled').length,16);
 assert.equal(settled.filter(result=>result.status==='rejected'&&result.reason.name==='AbortError').length,8);
 assert.ok(calls.every(([,init])=>{const body=JSON.parse(init.body);return !(body.charts||[body]).some(chart=>Number(chart.y)>=16);}));
});
test('prioritizes an interactive single over waiting batches',async()=>{
 calls=[];workspace='w';const pending=[];
 handler=(_url,init)=>new Promise(resolve=>pending.push(()=>{const body=JSON.parse(init.body);resolve(body.charts?{results:body.charts.map(chart=>({value:{data:[chart.y]}}))}:{data:[body.y]});}));
 const batch=Array.from({length:20},(_,index)=>request(String(index)));
 await tick();assert.equal(calls.length,4);
 const interactive=request('a',undefined,{filter_column:'x'});
 const nextInteractive=request('b',undefined,{filter_column:'x'});
 pending.shift()();await tick();
 assert.equal(JSON.parse(calls[4][1].body).y,'a');
 pending.shift()();await tick();
 assert.equal(JSON.parse(calls[5][1].body).y,'b');
 while(pending.length){pending.shift()();await tick();}
 await Promise.all([...batch,interactive,nextInteractive]);
});
test('reuses numeric column lookup for a schema and refreshes it for a replacement',()=>{
 let reads=0;
 const columns=Array.from({length:10000},(_,index)=>({get name(){reads++;return `c${index}`;},numeric:true}));
 const large={id:'large',columns};
 const c={...config('c9999'),x:'c0'};
 for(let i=0;i<100;i++)assert.notEqual(module.previewBatchKey(large,'v',c,c,'w'),null);
 assert.equal(reads,10000);
 const replacement={...large,columns:[{name:'c0',numeric:true},{name:'c9999',numeric:false}]};
 assert.equal(module.previewBatchKey(replacement,'v',c,c,'w'),null);
});
test('cancelling an entire pending group allows a fresh group with the same key',async()=>{
 calls=[];workspace='w';handler=async(_url,init)=>({data:[JSON.parse(init.body).y]});
 const controller=new AbortController();
 const cancelled=request('a',controller.signal);controller.abort();
 const fresh=request('b');
 await assert.rejects(cancelled,{name:'AbortError'});
 assert.deepEqual((await fresh).data,['b']);
 assert.equal(calls.length,1);
});
