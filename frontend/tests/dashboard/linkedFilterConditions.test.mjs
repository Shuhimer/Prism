import assert from 'node:assert/strict';
import test from 'node:test';
import {readFile} from 'node:fs/promises';
import ts from 'typescript';

const source=await readFile(new URL('../../src/features/dashboards/linkedFilterConditions.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {removeSelectionCondition,conditionLabel}=await import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));

test('removing one condition preserves the other and discards stale brush geometry',()=>{
 const x={column:'x',operator:'range',lower:1,upper:8};
 const y={column:'y',operator:'range',lower:2,upper:16};
 const original={conditions:[x,y],label:'x: 1–8 · y: 2–16',bounds:[[1,2],[8,16]]};
 const next=removeSelectionCondition(original,0,condition=>conditionLabel(condition,{x:'x',y:'y'}));
 assert.deepEqual(next,{conditions:[y],label:'y: 2–16'});
 assert.equal(original.conditions.length,2,'the saved selection is not mutated');
});

test('removing the final predicate clears the linked selection',()=>{
 assert.equal(removeSelectionCondition({conditions:[{column:'region',operator:'in',values:['East']}],label:'region: East'},0,conditionLabel),null);
});

test('close range bounds stay distinguishable on the filter chip',()=>{
 const condition={column:'amount',operator:'range',lower:100001.4,upper:100001.5};
 assert.equal(conditionLabel(condition,{x:'amount'}),'amount: 100001.4–100001.5');
});
