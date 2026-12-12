import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/features/analytics/columnResults.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext}}).outputText;
const {columnComparison,selectedColumnIndex,comparisonPresentation,initialColumnResultView}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
test('uses the existing persisted comparison without remapping dashboard table indices',()=>{
 const comparison={title:'Per-column results',columns:['column','p-value','p-value (Holm)'],rows:[{column:'a','p-value':.01,'p-value (Holm)':.02}]};
 const grouped={title:'a · Group summary',columns:['group','count'],rows:[{group:'A',count:10}]};
 const result={tables:[comparison,grouped],column_results:[{column:'a',status:'succeeded',result:{tables:[grouped]}}]};
 assert.equal(columnComparison(result),comparison);
 assert.equal(result.tables[1],grouped);
 assert.equal(result.column_results[0].result.tables[0],grouped);
});
test('partial failures remain comparison rows and plotted selection starts with a valid column',()=>{
 const result={tables:[],column_results:[{column:'empty',status:'failed',error:'No valid rows'},{column:'a',status:'succeeded',result:{used_rows:10,dropped_rows:3,metrics:[{label:'p-value',value:.01},{label:'p-value (Holm)',value:.02}]}}]};
 const table=columnComparison(result);
 assert.equal(table.rows.length,2);assert.equal(table.rows[0].error,'No valid rows');
 assert.equal(table.rows[1]['p-value (Holm)'],.02);assert.equal(table.rows[1].used_rows,10);
 assert.equal(selectedColumnIndex(result),1);
});
test('does not mix semantically different child tables into metrics',()=>{
 const result={tables:[],column_results:[{column:'a',status:'succeeded',result:{used_rows:10,dropped_rows:0,metrics:[{label:'p-value',value:.1}],tables:[{title:'Excluded groups',columns:['group','reason'],rows:[{group:'small',reason:'Few observations'}]}]}}]};
 assert.ok(!columnComparison(result).columns.includes('group'));
 assert.equal(result.column_results[0].result.tables[0].rows[0].group,'small');
});

test('comparison presentation keeps status beside the column and leaves stored results untouched',()=>{
 const raw={title:'Per-column results',columns:['column','status','used_rows','p-value','p-value (Holm)','error'],rows:[{column:'bad',status:'failed',used_rows:null,error:'Invalid column'},{column:'a',status:'succeeded',used_rows:10,'p-value':.01,'p-value (Holm)':.02}]};
 const original=structuredClone(raw);
 const view=comparisonPresentation(raw,key=>'translated:'+key);
 assert.deepEqual(view.columns.slice(0,3),['column','status','p-value']);
 for(const row of view.rows) for(const column of view.columns) assert.ok(Object.hasOwn(row,column));
 assert.equal(view.rows[0]['p-value'],null);assert.equal(view.rows[0].status,'translated:Failed');
 assert.deepEqual(raw,original);
});

const groupSource=await readFile(new URL('../../src/features/analytics/groupMeans.ts',import.meta.url),'utf8');
const groupJs=ts.transpileModule(groupSource,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {groupMeans}=await import(`data:text/javascript;base64,${Buffer.from(groupJs).toString('base64')}`);

test('group mean overview keeps the measured cohort, source names, genuine zero and missing observations distinct',()=>{
 const welch={method:'welch_anova',welch_test:{feature:'이익',group_column:'지역',groups:[
   {label:'수도권',n:15,source_rows:21,mean:0,mean_status:'zero'},
   {label:0,n:0,source_rows:5,mean:null,mean_status:'unavailable'},
   {label:'A&B',n:3,mean:null,mean_status:'underflow',mean_text:'-1.5E-330'},
 ]}};
 const expected=[{label:'수도권',count:15,mean:0},{label:'0',count:0,mean:null},{label:'A&B',count:3,mean:'-1.5E-330'}];
 assert.deepEqual(groupMeans(welch),{feature:'이익',group:'지역',groups:expected});
 assert.equal(groupMeans({...welch,column_results:[{column:'이익'}]}),null);
 assert.equal(groupMeans({...welch,method:'kruskal'}),null);
 assert.equal(groupMeans({method:'welch_anova',welch_test:{groups:[{label:'A',n:24}]}}),null);
});

test('classical ANOVA and independent t use saved group summary with the selected measure',()=>{
 const rows=[{group:'A',mean:10,count:12},{group:'B',mean:-4.25,count:3},{group:'bad count',mean:2,count:null}];
 for(const method of ['anova','ttest']) {
   const result={method,parameters:{features:['metric1'],group:'channel'},tables:[{title:'집단별 요약',rows}]};
   assert.deepEqual(groupMeans(result,'metric2'),{feature:'metric2',group:'channel',groups:[{label:'A',count:12,mean:10},{label:'B',count:3,mean:-4.25}]});
 }
});

test('multi-column inference keeps the tested family primary even when individual plots exist',()=>{
 for(const method of ['normality','onesample_t','ttest','paired_t','anova','welch_anova','dagostino_normality','anderson_normality','bootstrap_mean_ci','bayesian_mean','ks_2samp']) {
   const result={method,column_results:[{column:'a',result:{plot:{kind:'scatter'}}},{column:'b',result:{plot:{kind:'scatter'}}}]};
   assert.equal(initialColumnResultView(result),'comparison',method);
   assert.equal(initialColumnResultView({...result,column_results:result.column_results.slice(0,1)}),'column',method);
 }
});
test('plot-focused batches open directly while table-only and wholly failed batches retain their overview',()=>{
 for(const method of ['qq','ecdf','distribution_fit','seasonal_decompose']) {
   const result={method,column_results:[{column:'a',result:{plot:{kind:'scatter'}}},{column:'b',status:'failed'}]};
   assert.equal(initialColumnResultView(result),'column',method);
 }
 for(const method of ['descriptive','normality','regression']) {
   const result={method,column_results:[{column:'a',result:{tables:[]}},{column:'b',result:{tables:[]}}]};
   assert.equal(initialColumnResultView(result),'comparison',method);
   assert.equal(initialColumnResultView({...result,column_results:[{status:'failed'},{status:'failed'}]}),'comparison',method);
 }
});
