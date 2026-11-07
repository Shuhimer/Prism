import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from 'typescript';
const source=await readFile(new URL('../../src/features/tables/headerSummary.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {summarizeHeader}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
test('header histograms retain bounds, constants, missing and invalid values',()=>{
 const data=summarizeHeader([0,1,2,3,4,5,6,7,8,null,Infinity],'numeric');
 assert.equal(data.bins.reduce((n,b)=>n+b.count,0),9);
 assert.equal(data.bins[0].lower,0);assert.equal(data.bins.at(-1).upper,8);
 assert.equal(data.missing_count,1);assert.equal(data.invalid_count,1);
 assert.deepEqual(summarizeHeader([2,2],'numeric').bins,[{lower:2,upper:2,count:2,upper_inclusive:true}]);
 const extreme=summarizeHeader([-1e308,0,1e308],'numeric');
 assert.equal(extreme.bins.reduce((n,b)=>n+b.count,0),3);
 assert.equal(summarizeHeader([null],'numeric').valid_count,0);
});
test('categorical summaries bound output without losing tail or missing counts',()=>{
 const values=['a','a','b','c','d','e','f','g','h',null];
 const data=summarizeHeader(values,'text');assert.equal(data.categories.length,6);
 assert.equal(data.categories[0].value,'a');assert.equal(data.categories[0].count,2);
 assert.equal(data.categories.reduce((n,b)=>n+b.count,0)+data.other_count+data.missing_count,10);
});
