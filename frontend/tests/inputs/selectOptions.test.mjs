import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from 'typescript';
const source=await readFile(new URL('../../src/features/inputs/selectOptions.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext}}).outputText;
const {selectOptions}=await import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));
test('closed pickers do not read 10000 option labels',()=>{
 let reads=0;const options=Array.from({length:10000},(_,i)=>({value:String(i),get label(){reads++;return 'Column '+i;}}));
 assert.deepEqual(selectOptions(options,'','None',false),{matches:[],choices:[]});assert.equal(reads,0);
 const result=selectOptions(options,'Column 9999','None',true);assert.equal(result.choices.length,1);assert.equal(result.choices[0].value,'9999');
});
test('empty selection, whitespace and case-insensitive search retain picker semantics',()=>{
 const options=[{value:'',label:'Old empty'},{value:'x',label:'Revenue'},{value:'y',label:'Time'}];
 assert.deepEqual(selectOptions(options,'  ','Select',true).choices.map(x=>x.value),['','x','y']);
 assert.deepEqual(selectOptions(options,' REVENUE ','Select',true).choices.map(x=>x.value),['x']);
 assert.deepEqual(selectOptions(options,'not-found','Select',true).choices,[]);
});
test('search preserves disabled reasons for matching options without dropping them',()=>{
 const options=[{value:'small',label:'Small cohort',disabledReason:'Requires at least 5 rows.'},{value:'ready',label:'Ready cohort'}];
 const result=selectOptions(options,'small','Select',true);
 assert.deepEqual(result.matches,[options[0]]);
 assert.deepEqual(result.choices,[options[0]]);
 assert.equal(result.choices[0].disabledReason,'Requires at least 5 rows.');
});
