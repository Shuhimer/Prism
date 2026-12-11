import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/features/datasets/explorationMetadata.ts',import.meta.url),'utf8');
const dependency=ts.transpileModule(await readFile(new URL('../../src/features/datasets/distribution.ts',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText.replace("'./distribution'",`'data:text/javascript;base64,${Buffer.from(dependency).toString('base64')}'`);
const {explorationMetadata,missingCellSummary}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
const dataset={rows:10,columns:[{name:'value',numeric:true,dtype:'DOUBLE',unique:9,missing:2,unique_approximate:true},{name:'date',dtype:'DATE',unique:3,missing:0}],summary:[{column:'value',count:8,mean:0,min:0,max:0,median:0,std:0,median_approximate:true},{column:'legacy',count:3,mean:5,min:1,max:9}]};
test('schema search includes names and types, preserves numeric statistics for sorting',()=>{
 const value=explorationMetadata(dataset,'schema',' double ');
 assert.equal(value.rows.length,1);assert.equal(value.rows[0]['Distinct values'],9);assert.equal(value.rows[0]['Column kind'],'Numeric');
 assert.equal(value.rows[0]['Missing (%)'],20);assert.equal(value.rows[0]['Approximate statistics'],true);
 assert.equal(explorationMetadata({...dataset,rows:0},'schema','value').rows[0]['Missing (%)'],null);
 assert.equal(explorationMetadata(dataset,'schema','nothing').rows.length,0);
});
test('summary exposes existing cached median/std, preserving zero and missing legacy metrics',()=>{
 const before=structuredClone(dataset),value=explorationMetadata(dataset,'summary','VALUE');
 assert.equal(value.rows[0]['Median'],0);assert.equal(value.rows[0]['Standard deviation'],0);
 assert.equal(value.rows[0]['Approximate median'],true);
 assert.equal(explorationMetadata(dataset,'summary','legacy').rows[0]['Median'],null);
 assert.deepEqual(dataset,before);
});

test('distinguishes missing cells from affected columns, empty data and absent statistics',()=>{
 const summary=(rows, counts)=>missingCellSummary({rows,columns:counts.map(missing=>({missing}))});
 assert.deepEqual(summary(10,[0,3,1]),{cells:4,affectedColumns:2,total:30});
 assert.deepEqual(summary(10,[0,0]),{cells:0,affectedColumns:0,total:20});
 for(const counts of [[null],[undefined],[-1],[11],[NaN],[]])assert.equal(summary(10,counts),null);
 assert.equal(summary(0,[0]),null);
});

test('drill down shows only affected columns and keeps name search within that scope',()=>{
 const dataset={rows:4,columns:[{name:'region',dtype:'VARCHAR',missing:0},{name:'sales',dtype:'DOUBLE',missing:1},{name:'cost',dtype:'DOUBLE',missing:1}]};
 const names=(query,only)=>explorationMetadata(dataset,'schema',query,only).rows.map(row=>row.Column);
 assert.deepEqual(explorationMetadata(dataset,'schema','',true).columns.slice(0,3),['Column','Missing values','Missing (%)']);
 assert.deepEqual(names('',true),['sales','cost']);
 assert.deepEqual(names('sales',true),['sales']);
 assert.deepEqual(names('',false),['region','sales','cost']);
});
