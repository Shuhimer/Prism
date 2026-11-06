import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import ts from 'typescript';
const source = await readFile(new URL('../../src/features/tables/tableView.ts', import.meta.url), 'utf8');
const js = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText;
const { applyTableView, nextTableSort, emptyTableView, tableColumnKind, filterOperators } = await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
test('sorts numeric values across the whole result, keeps null last and does not mutate results', () => {
 const rows = [{x:2},{x:null},{x:100},{x:10}];
 const asc = nextTableSort(emptyTableView,'x');
 assert.deepEqual(applyTableView(rows,asc).map(r=>r.x),[2,10,100,null]);
 const desc=nextTableSort(asc,'x');
 assert.deepEqual(applyTableView(rows,desc).map(r=>r.x),[100,10,2,null]);
 assert.deepEqual(nextTableSort(desc,'x'),emptyTableView);
 assert.deepEqual(rows.map(r=>r.x),[2,null,100,10]);
});
test('multiple filters combine, literal characters stay literal, null differs from empty text', () => {
 const rows=[{x:2,name:'ALPHA'},{x:10,name:'alpha%'},{x:20,name:null},{x:30,name:''}];
 assert.deepEqual(applyTableView(rows,{sort:null,table_filters:[{column:'x',operator:'gt',value:'5'},{column:'name',operator:'contains',value:'ALPHA%'}]}),[rows[1]]);
 assert.deepEqual(applyTableView(rows,{sort:null,table_filters:[{column:'name',operator:'is_null',value:''}]}),[rows[2]]);
 assert.deepEqual(applyTableView(rows,{sort:null,table_filters:[{column:'name',operator:'eq',value:''}]}),[rows[3]]);
 assert.deepEqual(applyTableView(rows,{sort:null,table_filters:[{column:'x',operator:'gt',value:'NaN'}]}),[]);
});
test('ISO time values sort chronologically and reset restores original order', () => {
 const rows=[{time:'2026-11-03'},{time:'2025-01-01'},{time:null}];
 assert.deepEqual(applyTableView(rows,{sort:{column:'time',direction:'asc'},table_filters:[]}),[rows[1],rows[0],rows[2]]);
 assert.deepEqual(applyTableView(rows,emptyTableView),rows);
});
test('five sort priorities preserve direction, allow edits at limit, and reject a sixth', () => {
 let view=emptyTableView;
 for(const col of ['a','b','c','d','e'])view=nextTableSort(view,col);
 assert.deepEqual(view.sort.map(s=>s.column),['a','b','c','d','e']);
 assert.equal(nextTableSort(view,'f'),view);
 view=nextTableSort(view,'c');assert.equal(view.sort[2].direction,'desc');
 view=nextTableSort(view,'c');assert.deepEqual(view.sort.map(s=>s.column),['a','b','d','e']);
 const rows=[{a:1,b:2},{a:1,b:null},{a:1,b:3},{a:0,b:9}];
 assert.deepEqual(applyTableView(rows,{sort:[{column:'a',direction:'asc'},{column:'b',direction:'desc'}],table_filters:[]}),[rows[3],rows[2],rows[0],rows[1]]);
});
test('text exclusion is literal and case insensitive; inclusive bounds work',()=>{
 const rows=[{n:10,s:'A%_[hello]'},{n:20,s:'alpha'},{n:30,s:null}];
 assert.deepEqual(applyTableView(rows,{sort:null,table_filters:[{column:'s',operator:'not_contains',value:'%_['}]}),[rows[1]]);
 assert.deepEqual(applyTableView(rows,{sort:null,table_filters:[{column:'n',operator:'gte',value:'10'},{column:'n',operator:'lte',value:'20'}]}),rows.slice(0,2));
});

test('schema types override sampled representation and expose only appropriate operators',()=>{
 assert.equal(tableColumnKind('BIGINT',['9007199254740993']),'numeric');
 assert.equal(tableColumnKind('BIGINT[]',[]),'text');
 assert.equal(tableColumnKind('INTERVAL',[]),'text');
 assert.equal(tableColumnKind('DATE',['2026-01-01']),'date');
 assert.equal(tableColumnKind('BOOLEAN',[null]),'boolean');
 assert.equal(tableColumnKind('VARCHAR',[20260101]),'text');
 assert.equal(tableColumnKind(undefined,[null,1]),'numeric');
 assert.ok(!filterOperators('numeric').includes('contains'));
 assert.ok(filterOperators('text').includes('not_contains'));
 assert.deepEqual(filterOperators('boolean'),['eq','neq','is_null','not_null']);
});
