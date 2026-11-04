import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from 'typescript';
const js=ts.transpileModule(await readFile(new URL('../../src/features/charts/chartInteraction.ts',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {brushMode,brushSelection}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
const config={kind:'bar',x:'category',y:'sales'};
const data={data:['A','B','C'].map(label=>({label})),selections:['A','B','C'].map(value=>({conditions:[{column:'category',operator:'in',values:[value]}]}))};
test('categorical drag unions exact raw values; aggregate sales never become raw filters',()=>{
 assert.deepEqual(brushSelection(config,data,{coordRange:[0,1]}).conditions,[{column:'category',operator:'in',values:['A','B']}]);
 assert.equal(brushSelection(config,data,{coordRange:[0.1,0.2]}),null);
});
test('horizontal uses category Y; numeric/time lines use source X only',()=>{
 assert.equal(brushMode({...config,kind:'horizontal'},data),'lineY');
 for(const type of ['time','value'])assert.deepEqual(brushSelection({...config,kind:'line'}, {...data,x_axis_type:type},{coordRange:[200,100]}).conditions,[{column:'category',operator:'range',lower:100,upper:200}]);
});
test('grouped selections do not mix series into false AND predicates',()=>{
 const payload={extended:true,data:[{x:'A'},{x:'A'},{x:'B'}],selections:[0,1,2].map(i=>({conditions:[{column:'category',operator:'in',values:[i<2?'A':'B']},{column:'segment',operator:'in',values:[String(i)]}]}))};
 assert.deepEqual(brushSelection({...config,kind:'grouped'},payload,{coordRange:[0,0]}).conditions,[{column:'category',operator:'in',values:['A']}]);
});
test('scatter matrix uses selected subplot dimensions, not builder X/Y',()=>{
 assert.deepEqual(brushSelection({...config,kind:'scatter_matrix'},{dimensions:[{name:'a'},{name:'b'}]},{xAxisIndex:2,coordRange:[[1,2],[3,4]]}).conditions,[{column:'a',operator:'range',lower:1,upper:2},{column:'b',operator:'range',lower:3,upper:4}]);
 assert.equal(brushSelection({...config,kind:'scatter'},data,{coordRange:[[NaN,2],[1,3]]}),null);
});
test('KDE brush selects observations, not density or grouping',()=>{
 assert.equal(brushSelection({...config,kind:'kde'},data,{coordRange:[2,8]}).conditions[0].column,'sales');
});
test('disjoint bucket ranges are not broadened into unselected rows',()=>{
 const payload={...data,selections:[0,1,2].map(i=>({conditions:[{column:'n',operator:'range',lower:i*10,upper:i*10+5}]}))};
 assert.equal(brushSelection({...config,kind:'histogram'},payload,{coordRange:[0,1]}),null);
});
test('unsupported category counts are rejected before the server query',()=>{
 const data={data:Array.from({length:201},(_,i)=>({label:String(i)})),selections:Array.from({length:201},(_,i)=>({conditions:[{column:'category',operator:'in',values:[String(i)]}]}))};
 assert.equal(brushSelection(config,data,{coordRange:[0,200]}),null);
});
test('time chip text retains temporal meaning and matrix panel identity is mandatory',()=>{
 const selection=brushSelection({...config,kind:'line'},{...data,x_axis_type:'time'},{coordRange:[0,86400000]});
 assert.match(selection.label,/1970-01-01/);
 assert.equal(brushSelection({...config,kind:'scatter_matrix'},{dimensions:[{name:'a'},{name:'b'}]},{coordRange:[[1,2],[3,4]]}),null);
 assert.equal(brushSelection({...config,kind:'geo'},data,{coordRange:[[1,2],[3,4]]}).conditions[0].column,'category');
});
test('matrix rectangle retains both categorical axes without inventing cell measures',()=>{
 const payload={extended:true,data:[{x:'A',group:'G1'},{x:'A',group:'G2'},{x:'B',group:'G1'}],selections:[0,1,2].map(i=>({conditions:[{column:'category',operator:'in',values:[i<2?'A':'B']}]}))};
 const result=brushSelection({...config,kind:'matrix_heatmap',group:'segment'},payload,{coordRange:[[0,1],[1,1]]});
 assert.deepEqual(result.conditions,[{column:'category',operator:'in',values:['A','B']},{column:'segment',operator:'in',values:['G2']}]);
});
