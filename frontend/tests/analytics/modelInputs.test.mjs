import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/features/analytics/modelInputs.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext}}).outputText;
const {modelInputIssues}=await import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));
test('inference distinguishes missing from nonnumeric predictors and allows unrelated columns',()=>{
 const features=['x','z','w'];const columns=[{name:'x',numeric:true},{name:'z',numeric:false},{name:'extra',numeric:true}];
 assert.deepEqual(modelInputIssues(features,columns),{missing:['w'],nonnumeric:['z']});
 assert.deepEqual(modelInputIssues(['x'],columns),{missing:[],nonnumeric:[]});
 assert.deepEqual(modelInputIssues(features,[]),{missing:features,nonnumeric:[]});
});
test('predictor matching is exact for unusual names and metadata remains unchanged',()=>{
 const columns=[{name:'__proto__',numeric:true},{name:'X',numeric:true},{name:' x ',numeric:false}];const original=structuredClone(columns);
 assert.deepEqual(modelInputIssues(['__proto__','x',' x '],columns),{missing:['x'],nonnumeric:[' x ']});
 assert.deepEqual(columns,original);
});
