import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from 'typescript';
const source=await readFile(new URL('../../src/features/analytics/columnResults.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext}}).outputText;
const {columnComparison,selectedColumnIndex,comparisonPresentation}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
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
