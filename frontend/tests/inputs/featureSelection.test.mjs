import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/features/inputs/featureSelection.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {addFeatures,removeFeatures}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
test('bulk additions preserve ordered features and deduplicate within capacity',()=>{
 assert.deepEqual(addFeatures(['b','a'],['a','c','d'],3),['b','a','c']);
 assert.deepEqual(addFeatures(['b','a'],['c'],1),['b','a']);
});
test('excluding search matches leaves other selected pages untouched',()=>{
 assert.deepEqual(removeFeatures(['alpha','beta','gamma'],['beta','delta']),['alpha','gamma']);
});
