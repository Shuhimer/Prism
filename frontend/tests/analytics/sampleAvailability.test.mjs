import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';

const source=await readFile(new URL('../../src/features/analytics/guidance/sampleAvailability.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {sampleIssue}=await import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));
const requirement={minimum_rows:5,unit:'dataset_rows',reason:'Need at least five rows.'};

test('only a proven dataset-row shortfall creates a sample issue',()=>{
 assert.deepEqual(sampleIssue(4,requirement),{minimum:5,available:4,reason:requirement.reason});
 assert.equal(sampleIssue(5,requirement),null);
 assert.equal(sampleIssue(6,requirement),null);
});

test('unknown or malformed row metadata cannot falsely disable a method',()=>{
 for(const rows of [undefined,null,'4',NaN,Infinity,-1,1.5,true])assert.equal(sampleIssue(rows,requirement),null,String(rows));
 assert.equal(sampleIssue(0,undefined),null);
 assert.equal(sampleIssue(0,{...requirement,minimum_rows:0}),null);
 assert.equal(sampleIssue(0,{...requirement,minimum_rows:-2}),null);
 assert.equal(sampleIssue(0,{...requirement,minimum_rows:2.5}),null);
 assert.equal(sampleIssue(0,{...requirement,unit:'valid_rows'}),null);
});

test('adjustable/default-dependent notes do not become row-count prohibitions',()=>{
 const dynamic={...requirement,minimum_rows:1,dynamic_notes:['Depends on chosen resamples and feature family.']};
 assert.equal(sampleIssue(1,dynamic),null);
});
