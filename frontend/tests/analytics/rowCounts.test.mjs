import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/features/analytics/rowCounts.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext}}).outputText;
const {analysisRowCounts,pairwiseRowRange}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
const display=result=>analysisRowCounts(result,String,'Unknown');
const child=(used,dropped)=>({status:'succeeded',result:{used_rows:used,dropped_rows:dropped}});
test('single ANOVA counts include zero excluded rows',()=>{
 assert.deepEqual(display({used_rows:24,dropped_rows:0}),{perColumn:false,used:'24',excluded:'0'});
});
test('multi-column ANOVA reports a range, not a blank or double-counted total',()=>{
 assert.deepEqual(display({used_rows:null,dropped_rows:null,column_results:[child(24,0),child(20,4),{status:'failed'}]}),{perColumn:true,used:'20–24',excluded:'0–4'});
 assert.equal(display({column_results:[child(24,0),child(24,0)]}).used,'24');
});
test('unknown stored counts and all failures are not invented as zero',()=>{
 assert.equal(display({column_results:[child(24,0),child(undefined,undefined)]}).used,'Unknown');
 assert.equal(display({column_results:[{status:'failed'}]}).used,'Unknown');
 assert.equal(display({used_rows:null,dropped_rows:null}).used,'Unknown');
});

test('correlation reports the observed range across different columns and preserves zero',()=>{
 const tables=[{title:'Pairwise observation counts',columns:['column','x','y','z'],rows:[
  {column:'x',x:12,y:8,z:8},{column:'y',x:8,y:8,z:4},{column:'z',x:8,y:4,z:8}
 ]}];
 assert.equal(pairwiseRowRange({tables},String,'Unknown'),'4–8');
 tables[0].rows[1].z=tables[0].rows[2].y=0;
 assert.equal(pairwiseRowRange({tables},String,'Unknown'),'0–8');
 assert.equal(pairwiseRowRange({tables:[]},String,'Unknown'),'Unknown');
});
