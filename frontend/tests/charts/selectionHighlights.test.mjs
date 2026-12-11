import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/features/charts/selectionHighlights.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext}}).outputText;
const {selectionHighlights,selectionMatcher}=await import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));
const category=value=>({conditions:[{column:'group',operator:'in',values:[value]}]});
test('large selections form one array of raw indices per series',()=>{
 const points=Array.from({length:100000},(_,i)=>({linkedSelection:category(i%2?'A':'B')}));
 const batch=selectionHighlights([{data:points},{data:[null,{}, {linkedSelection:category('A')}]}],category('A'));
 assert.equal(batch.length,2);assert.equal(batch[0].dataIndex.length,50000);assert.equal(batch[0].dataIndex[0],1);assert.equal(batch[0].dataIndex.at(-1),99999);assert.deepEqual(batch[1],{seriesIndex:1,dataIndex:[2]});
});
test('matching retains category-subset, null and strict numeric endpoint semantics',()=>{
 const matches=selectionMatcher({conditions:[{column:'group',operator:'in',values:['A',null]}]});
 assert.ok(matches(category(null)));assert.ok(matches(category('A')));assert.equal(matches(category('B')),false);
 const range=(lower,upper,inclusive)=>({conditions:[{column:'value',operator:'range',lower,upper,upper_inclusive:inclusive}]});
 const bounded=selectionMatcher(range(0,10,false));
 assert.ok(bounded(range(0,9,true)));assert.equal(bounded(range(0,10,true)),false);assert.ok(bounded(range(0,10,false)));assert.equal(bounded(range(-1,5,false)),false);
});
