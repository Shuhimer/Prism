import assert from 'node:assert/strict';
import test from 'node:test';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';

const source=await readFile(new URL('../../src/features/dashboards/filterUndo.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {recordFilterChange,stepFilterHistory}=await import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));

test('navigate several filters, redo a reset, branch after undo',()=>{
 const add=(h,from,to)=>recordFilterChange(h,'board','v1',from,to);
 const history=add(add(null,[],['A']),['A'],[]);
 const one=stepFilterHistory(history,-1);
 assert.deepEqual(one.states[one.cursor],['A']);
 const two=stepFilterHistory(one,-1);
 assert.equal(stepFilterHistory(two,-1),null);
 const replay=stepFilterHistory(stepFilterHistory(two,1),1);
 assert.deepEqual(replay.states[replay.cursor],[]);
 const branch=add(one,['A'],['B']);
 assert.equal(stepFilterHistory(branch,1),null);
 assert.deepEqual(branch.states,[[],['A'],['B']]);
});

test('limit to 20 changes and isolate boards and data revisions',()=>{
 let h=null;
 for(let i=0;i<35;i++)h=recordFilterChange(h,'board','v1',i,i+1);
 assert.equal(h.states.length,21);
 assert.equal(h.states[0],15);
 for(const [board,guard] of [['other','v1'],['board','v2']]){
   assert.deepEqual(recordFilterChange(h,board,guard,0,1).states,[0,1]);
 }
});
