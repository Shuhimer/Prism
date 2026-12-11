import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/lib/async/retainSnapshot.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext}}).outputText;
const {retainSnapshot}=await import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));
test('unchanged snapshots keep identity while versions, status, names and deletions propagate',()=>{
 const old=[{id:'a',name:'source',managed_source:{status:'ready',version:'v1'}}];
 assert.equal(retainSnapshot(old,structuredClone(old)),old);
 for(const patch of [{name:'renamed'},{managed_source:{status:'building',version:'v1'}},{managed_source:{status:'ready',version:'v2'}}]){
  const next=[{...old[0],...patch}];assert.equal(retainSnapshot(old,next),next);
 }
 assert.deepEqual(retainSnapshot(old,[]),[]);
 assert.equal(old[0].name,'source');
});
