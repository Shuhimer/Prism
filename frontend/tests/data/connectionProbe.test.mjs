import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const transpile=source=>'data:text/javascript;base64,'+Buffer.from(ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText).toString('base64');
const {connectionProbe}=await import(transpile(await readFile(new URL('../../src/features/connections/connectionProbe.ts',import.meta.url),'utf8')));
// Keep the real API queue, 202 handling, polling, unwrapping and error handling.
// Replace browser-only URL, localization and telemetry dependencies.
const apiSource=(await readFile(new URL('../../src/api.ts',import.meta.url),'utf8'))
 .replace(/import \{formatNumber\}[^;]+;/,"const formatNumber=String;")
 .replace(/import \{ scopedApiUrl \}[^;]+;/,"const scopedApiUrl=url=>url;")
 .replace(/import \{ recordMeasurement \}[^;]+;/,"const recordMeasurement=()=>{};")
 .replace(/import \{ locale, t, tr, translateMessage \}[^;]+;/,"const locale=()=> 'en',t=value=>value,translateMessage=value=>value,tr=(parts,...values)=>String.raw({raw:parts},...values);");
const {api,post}=await import(transpile(apiSource));
const endpoint='/admin/connections/orders/test';
function mockFetch(t,responses){const requests=[];const original=globalThis.fetch;globalThis.fetch=async url=>{requests.push(url);assert.ok(responses.length,'Unexpected extra fetch: '+url);const [status,payload]=responses.shift();return new Response(JSON.stringify(payload),{status,headers:{'Content-Type':'application/json'}});};t.after(()=>{globalThis.fetch=original;});return requests;}
test('real api polls 202 once and unwraps result.value before probe validation',async t=>{
 const requests=mockFetch(t,[[202,{id:'probe',status:'queued'}],[200,{id:'probe',status:'succeeded',result:{value:{ok:true,scope:'HTTP endpoint headers (no data extraction)'}}}]]);
 assert.equal(await connectionProbe(()=>api(endpoint,post({revision:1}))),'HTTP endpoint headers (no data extraction)');
 assert.deepEqual(requests,[endpoint,'/jobs/probe']);
});
test('real api propagates failed probe jobs without reporting success',async t=>{
 const requests=mockFetch(t,[[202,{id:'probe',status:'queued'}],[200,{id:'probe',status:'failed',error:'Access denied'}]]);
 await assert.rejects(connectionProbe(()=>api(endpoint,post({revision:1}))),/Access denied/);assert.deepEqual(requests,[endpoint,'/jobs/probe']);
});
test('real api propagates rejected submissions and probe rejects invalid success values',async t=>{
 mockFetch(t,[[403,{detail:'Forbidden'}],[200,{ok:true,scope:''}],[202,{id:'invalid',status:'queued'}],[200,{id:'invalid',status:'succeeded',result:{value:{ok:false,scope:'incorrect'}}}]]);
 await assert.rejects(connectionProbe(()=>api(endpoint,post({revision:1}))),/Forbidden/);
 await assert.rejects(connectionProbe(()=>api(endpoint,post({revision:1}))),/invalid result/);
 await assert.rejects(connectionProbe(()=>api(endpoint,post({revision:1}))),/invalid result/);
});
