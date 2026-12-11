import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/features/connections/initialManagedBuild.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source.replace(/^import .*;$/gm,''),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const load=(state)=>{
 const calls=[];
 const api=async(path)=>{calls.push(path);return path.endsWith('/refresh')?{result:{dataset_id:'dataset'}}:state;};
 const build=new Function('api','post','waitJob','t','ApiError',js.replace('export async function','return async function'))(api,v=>v,async v=>v,v=>v,Error);
 return {calls,build:()=>build('source',new AbortController().signal)};
};
test('initial build requires explicit refresh permission for idle registrations',async()=>{
 for(const can_refresh of [false,undefined]){
  const {calls,build}=load({can_refresh,active_job:null,current_version_id:null});
  await assert.rejects(build(),/Only source owners/);
  assert.deepEqual(calls,['/managed-sources/source']);
 }
 const {calls,build}=load({can_refresh:true,active_job:null,current_version_id:null});
 assert.equal(await build(),'dataset');
 assert.equal(calls.at(-1),'/managed-sources/source/refresh');
});
test('read-only users can reuse an existing version or join an active build',async()=>{
 const published=load({can_refresh:false,active_job:null,current_version_id:'version'});
 assert.equal(await published.build(),'source');
 const running=load({can_refresh:false,active_job:'job',current_version_id:null,result:{dataset_id:'dataset'}});
 assert.equal(await running.build(),'dataset');
 assert.ok(!running.calls.some(path=>path.endsWith('/refresh')));
});
