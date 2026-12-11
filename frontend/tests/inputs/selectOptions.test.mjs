import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/features/inputs/selectOptions.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext}}).outputText;
const {selectOptions,catalogOptions,optionWindow}=await import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));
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
test('source icon metadata survives name and kind search alongside unavailable-state labels',()=>{
 const icon={source:'postgres'};
 const options=[{value:'postgres',label:'Database · PostgreSQL · Driver not installed',leadingIcon:icon,disabledReason:'Driver not installed'}];
 for(const query of ['postgres','database','not installed']){
  const result=selectOptions(options,query,'Select',true);
  assert.equal(result.choices[0],options[0]);
  assert.equal(result.choices[0].leadingIcon,icon);
 }
});

test('required source catalogs have no selectable empty option and search family/vendor/kind',()=>{
 const options=catalogOptions([
  {value:'postgres',label:'PostgreSQL',group:'Database'},
  {value:'s3',label:'S3 / MinIO',group:'Storage'},
  {value:'sqlserver',label:'SQL Server',group:'Database'},
  {value:'jdbc',label:'Custom JDBC',group:'Database'},
  {value:'',label:'Choose'},
 ]);
 assert.deepEqual(selectOptions(options,'','Choose',true,true).choices.map(x=>x.value),['postgres','sqlserver','jdbc','s3']);
 for(const query of ['Database','SQL Server','sqlserver']){
  const choices=selectOptions(options,query,'Choose',true,true).choices;
  assert.ok(choices.some(x=>x.value==='sqlserver'));
  assert.ok(choices.every(x=>x.value!==''));
 }
 assert.deepEqual(selectOptions(options,'unmatched','Choose',true,true).choices,[]);
});

test('large option lists have bounded pages including late keyboard selections',()=>{
 const choices=Array.from({length:10001},(_,index)=>index);
 assert.deepEqual(optionWindow(choices,0),{start:0,visible:choices.slice(0,100),hasPrevious:false,hasNext:true});
 assert.deepEqual(optionWindow(choices,9999),{start:9900,visible:choices.slice(9900,10000),hasPrevious:true,hasNext:true});
 assert.deepEqual(optionWindow(choices,10000),{start:10000,visible:[10000],hasPrevious:true,hasNext:false});
});
