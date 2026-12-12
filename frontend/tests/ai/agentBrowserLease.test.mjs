import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/features/ai/agentBrowserLease.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source.replace("import {selectedWorkspace} from '../home/workspaceUrl';","const selectedWorkspace = () => globalThis.testWorkspace;").replace("import {uuid} from '../../types';","const uuid = () => globalThis.nextUuid();"),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const data='data:text/javascript;base64,'+Buffer.from(js).toString('base64');
const storage=new Map();globalThis.sessionStorage={getItem:key=>storage.get(key)??null,setItem:(key,value)=>storage.set(key,value),removeItem:key=>storage.delete(key)};
const win=new EventTarget(),doc=new EventTarget();globalThis.window=win;globalThis.document=doc;doc.hidden=false;globalThis.testWorkspace='w';
let tick;win.setInterval=(fn,ms)=>{assert.equal(ms,20000);tick=fn;return 1;};win.clearInterval=()=>{tick=undefined;};
const held=new Set();Object.defineProperty(globalThis,'navigator',{configurable:true,value:{locks:{request:async(name,options,callback)=>{const taken=held.has(name);if(!taken)held.add(name);await callback(taken?null:{name});}}}});
let sequence=0;globalThis.nextUuid=()=>`12345678-1234-4123-8123-${String(++sequence).padStart(12,'0')}`;
const calls=[];let responses=[];globalThis.fetch=async(url,init)=>{calls.push({url,init});return responses.shift()??{ok:true,headers:new Headers({'X-Prism-Browser-Runs':'1'})};};
const lease=await import(data+'#first');const flush=()=>new Promise(resolve=>setTimeout(resolve,0));
test('heartbeat survives navigation and avoids clearing workspaces while a start is pending',async()=>{
 const stop=lease.startAgentBrowserHeartbeat();await flush();assert.equal(calls.length,0);
 responses.push({ok:true,headers:new Headers({'X-Prism-Browser-Runs':'0'})});
 const pending=await lease.beginAgentBrowserRun();await flush();assert.equal(calls.length,1);assert.deepEqual(JSON.parse(calls[0].init.body),{browser_session:pending.browserSession});
 tick();await flush();assert.equal(calls.length,2);pending.finish();await flush();assert.equal(calls.length,3);
 doc.hidden=false;doc.dispatchEvent(new Event('visibilitychange'));await flush();assert.equal(calls.length,4);
 globalThis.testWorkspace='other';const next=await lease.beginAgentBrowserRun();await flush();assert.equal(calls.length,6);next.finish();await flush();
 assert.ok(calls.some(call=>call.url.endsWith('__workspace=other')));assert.ok(calls.some(call=>call.url.endsWith('__workspace=w')));
 responses=[{ok:true,headers:new Headers({'X-Prism-Browser-Runs':'0'})},{ok:true,headers:new Headers({'X-Prism-Browser-Runs':'0'})}];tick();await flush();const idle=calls.length;tick();await flush();assert.equal(calls.length,idle);
 stop();assert.equal(tick,undefined);
});
test('a tab inheriting another live tab session gets a different session and does not renew its work',async()=>{
 const prior=await lease.agentBrowserSession();storage.set('prism.agent.browser-session-used',JSON.stringify(['w']));
 const other=await import(data+'#other');const id=await other.agentBrowserSession();assert.notEqual(id,prior);
 const before=calls.length;const stop=other.startAgentBrowserHeartbeat();await flush();assert.equal(calls.length,before);stop();
});
test('denied lock and channel APIs do not prevent submitting a run',async()=>{
 Object.defineProperty(globalThis,'navigator',{configurable:true,value:{locks:{request(){throw new Error('denied');}}}});
 const original=globalThis.BroadcastChannel;globalThis.BroadcastChannel=class{constructor(){throw new Error('denied');}};
 try{const module=await import(data+'#denied');const value=await module.agentBrowserSession();assert.match(value,/^[0-9a-f-]{36}$/);}finally{globalThis.BroadcastChannel=original;}
});
