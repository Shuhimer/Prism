import assert from 'node:assert/strict';
import test from 'node:test';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';

const source=await readFile(new URL('../../src/features/dashboards/filterPause.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {toggleFilterPause,enabledFilterSelections}=await import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));

test('pausing a source removes all its conditions from application without losing them',()=>{
 const selections=[{widgetId:'a',selection:{conditions:[{column:'x'},{column:'y'}]}},{widgetId:'b',selection:{conditions:[{column:'z'}]}}];
 const paused=toggleFilterPause(selections,'a');
 assert.deepEqual(enabledFilterSelections(paused),[selections[1]]);
 assert.deepEqual(paused[0].selection,selections[0].selection);
 assert.equal(selections[0].paused,undefined);
 const resumed=toggleFilterPause(paused,'a');
 assert.deepEqual(enabledFilterSelections(resumed).map(item=>item.selection),selections.map(item=>item.selection));
});
