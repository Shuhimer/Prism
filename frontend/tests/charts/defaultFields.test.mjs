import test from 'node:test';import assert from 'node:assert/strict';import {readFile} from 'node:fs/promises';import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/features/charts/defaultFields.ts',import.meta.url),'utf8');const {defaultChartFields}=await import('data:text/javascript;base64,'+Buffer.from(ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText).toString('base64'));
const numeric=name=>({name,numeric:true,unique:100}),category=name=>({name,numeric:false,unique:4});
test('model row identities never become initial axes and prediction is the starting measure',()=>{
 const value=defaultChartFields({columns:[numeric('__prism_row_id'),category('category'),numeric('x'),numeric('analysis_prediction'),category('analysis_status')]});assert.equal(value.x,'category');assert.equal(value.y,'analysis_prediction');assert.equal(value.size,'x');
 for(const field of ['x','y','group','size'])assert.notEqual(value[field],'__prism_row_id');
});
test('collision-prefixed snapshot identities and internal status are excluded, ordinary defaults remain',()=>{
 const value=defaultChartFields({columns:[numeric('____prism_row_id'),category('analysis_status'),category('region'),numeric('cost'),numeric('revenue')]});assert.equal(value.x,'region');assert.equal(value.y,'revenue');assert.equal(value.aggregation,'sum');
 const text=defaultChartFields({columns:[numeric('__prism_row_id'),category('name')]});assert.equal(text.y,'name');assert.equal(text.aggregation,'count');
 const empty=defaultChartFields({columns:[numeric('__prism_row_id')]});assert.equal(empty.x,'');assert.equal(empty.y,'');
});

test('empty columns are excluded and coverage beats source position',()=>{
 const value=defaultChartFields({rows:100,columns:[{...category('empty'),missing:100},{...numeric('empty_number'),missing:100},{...numeric('sparse'),missing:95},{...category('sparse_category'),missing:90},{...numeric('complete'),missing:0},{...category('complete_category'),missing:0}]});
 assert.equal(value.x,'complete_category');assert.equal(value.y,'complete');
 assert.equal(defaultChartFields({rows:100,columns:[{...numeric('empty'),missing:100}]}).y,'');
});
