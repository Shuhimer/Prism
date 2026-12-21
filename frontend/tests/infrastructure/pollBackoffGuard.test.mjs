import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const load=async(path,patch=s=>s)=>{const source=await readFile(new URL(path,import.meta.url),'utf8');const js=ts.transpileModule(patch(source),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;return import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));};
globalThis.__react=undefined;
const {pollDelay}=await load('../../src/lib/pollBackoff.ts');
test('poll delay doubles per failure and caps at 60s',()=>{
 assert.deepEqual([0,1,2,3,4,5,100].map(n=>pollDelay(n)),[5000,10000,20000,40000,60000,60000,60000]);
});
test('beforeunload guard registers only while dirty',async()=>{
 const win=new EventTarget();globalThis.window=win;
 let cleanup,deps;
 const react={useEffect:(fn,d)=>{deps=d;cleanup=fn();}};
 globalThis.__react=react;
 const mod=await load('../../src/lib/useBeforeUnloadGuard.ts',s=>s.replace(/import\s*\{\s*useEffect\s*\}\s*from\s*['"]react['"];?/,"const {useEffect}=globalThis.__react;"));
 const fire=()=>{const e=new Event('beforeunload',{cancelable:true});win.dispatchEvent(e);return e.defaultPrevented;};
 mod.useBeforeUnloadGuard(false);assert.equal(fire(),false);
 mod.useBeforeUnloadGuard(true);assert.equal(fire(),true);assert.deepEqual(deps,[true]);
 cleanup();assert.equal(fire(),false);
});
