import assert from 'node:assert/strict';
import test from 'node:test';
import {readFile} from 'node:fs/promises';
import ts from 'typescript';

const source=await readFile(new URL('../../src/features/dashboards/filterUndo.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {canRestoreFilterUndoSnapshot,createFilterUndoSnapshot,restoreFilterUndoSnapshot}=await import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));

test('filter undo is one-shot and scoped to the same board and filter origin version',()=>{
 const prior=[{widgetId:'chart-a',conditions:[{column:'x',operator:'range',lower:1,upper:4}]}];
 const snapshot=createFilterUndoSnapshot('board-a','source-schema-v1',prior);
 prior[0].conditions[0].lower=99;
 const restored=restoreFilterUndoSnapshot(snapshot,'board-a','source-schema-v1');
 assert.equal(restored[0].conditions[0].lower,1,'the snapshot is an independent copy');
 assert.equal(restoreFilterUndoSnapshot(snapshot,'board-b','source-schema-v1'),null);
 assert.equal(restoreFilterUndoSnapshot(snapshot,'board-a','source-schema-v2'),null);
 assert.equal(canRestoreFilterUndoSnapshot(snapshot,'board-a','source-schema-v1'),true);
 assert.equal(canRestoreFilterUndoSnapshot(snapshot,'board-a','source-schema-v2'),false);
});

test('undo snapshots retain a JSON clone fallback when structuredClone is unavailable',()=>{
 const native=globalThis.structuredClone;
 try{
  globalThis.structuredClone=undefined;
  const snapshot=createFilterUndoSnapshot('board-a','v1',[{conditions:[{column:'region',operator:'in',values:['East']}]}]);
  const restored=restoreFilterUndoSnapshot(snapshot,'board-a','v1');
  assert.deepEqual(restored,snapshot.value);
  assert.notEqual(restored,snapshot.value);
 }finally{globalThis.structuredClone=native;}
});
