import test from 'node:test';
import assert from 'node:assert/strict';
import {loadTableModule} from './tableModule.mjs';
const { tableFilterValue,tableFilterDisplayValue,applyTableView, nextTableSort, emptyTableView, tableColumnKind, filterOperators, setHeaderSelection }=await loadTableModule('tableView');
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

test('summary selections replace only owned filters and preserve manual conditions and sorting',()=>{
 const manual={column:'x',operator:'gte',value:'3'},old={column:'x',operator:'lt',value:'8',source:'header_summary'};
 const view={sort:[{column:'other',direction:'desc'}],table_filters:[manual,old,{column:'group',operator:'eq',value:'A'}]};
 const next=setHeaderSelection(view,'x',[{column:'x',operator:'lte',value:'5'}]);
 assert.equal(next.table_filters.length,3);assert.deepEqual(next.table_filters[0],manual);assert.deepEqual(next.sort,view.sort);
 const full={sort:null,table_filters:Array.from({length:100},()=>manual)};assert.equal(setHeaderSelection(full,'x',[{column:'x',operator:'eq',value:'5'}]),full);
 assert.equal(setHeaderSelection(next,'x',[]).table_filters.length,2);assert.equal(view.table_filters[1],old);
 const rows=[{c:'a'},{c:'b'},{c:'c'},{c:null}];
 assert.deepEqual(applyTableView(rows,{sort:null,table_filters:[{column:'c',operator:'in',value:'',values:['a','c']}]}),[rows[0],rows[2]]);
 assert.deepEqual(applyTableView(rows,{sort:null,table_filters:[{column:'c',operator:'not_in',value:'',values:['a','c']}]}),[rows[1]]);
});


test('header range chips abbreviate numeric tails while preserving exact filter semantics',()=>{
 const original={column:'amount',source:'header_summary',operator:'gte',value:'19.833333333333332'};
 assert.equal(tableFilterDisplayValue(original),'≈19.8333');
 assert.equal(tableFilterValue(original),'19.833333333333332');
 assert.equal(tableFilterDisplayValue({...original,value:'1e-12'}),'1e-12');
 assert.equal(tableFilterDisplayValue({...original,value:'-2.5'}),'-2.5');
 assert.equal(tableFilterDisplayValue({...original,value:'NaN'}),'NaN');
 assert.equal(tableFilterDisplayValue({...original,source:undefined}),original.value);
 assert.equal(tableFilterDisplayValue({...original,operator:'in',values:['000123','東京']}),'000123, 東京');
 assert.deepEqual(applyTableView([{amount:19.83331},{amount:19.83334}],{sort:null,table_filters:[original]}),[{amount:19.83334}]);
});


test('header chips flag exact Decimal digits lost before display rounding',()=>{
 const filter={column:'amount',source:'header_summary',operator:'gte',value:'0.10000000000000000001'};
 assert.equal(tableFilterDisplayValue(filter),'≈0.1');
 assert.equal(tableFilterDisplayValue({...filter,value:'0.10000000000000000000'}),'0.1');
 assert.equal(tableFilterDisplayValue({...filter,value:'9999999999999999.0001'}),'≈10000000000000000');
 assert.equal(tableFilterValue(filter),'0.10000000000000000001');
});

test('typed preview Decimal and BIGINT strings sort and filter without Number conversion',()=>{
 const rows=[{id:'9007199254740993',n:'10.00000000000000000001'},{id:'9007199254740992',n:'9.00000000000000000001'},{id:'9007199254740994',n:'9.00000000000000000002'},{id:'9007199254740995',n:'-9.00000000000000000001'}];
 const types={id:'BIGINT',n:'DECIMAL(38,20)'};
 assert.deepEqual(applyTableView(rows,{sort:{column:'n',direction:'asc'},table_filters:[]},types).map(r=>r.id),['9007199254740995','9007199254740992','9007199254740994','9007199254740993']);
 for(const operator of ['eq','in'])assert.deepEqual(applyTableView(rows,{sort:null,table_filters:[{column:'id',operator,value:'9007199254740993',values:['9007199254740993']}]},types),[rows[0]]);
 assert.deepEqual(applyTableView(rows,{sort:null,table_filters:[{column:'n',operator:'gt',value:'9.00000000000000000001'}]},types),[rows[0],rows[2]]);
 assert.deepEqual(applyTableView([{code:'02'},{code:'2'}],{sort:null,table_filters:[{column:'code',operator:'eq',value:'2'}]},{code:'VARCHAR'}),[{code:'2'}]);
});

test('native Float cells retain floating point literal semantics',()=>{assert.deepEqual(applyTableView([{x:.1}],{sort:null,table_filters:[{column:'x',operator:'eq',value:'0.10000000000000000001'}]},{x:'DOUBLE'}),[{x:.1}]);});

test('type metadata reads no cells and inference stops after first non-null cell', async () => {
 const {tableColumnKinds}=await loadTableModule('tableView');
 let reads=0;
 const rows=Array.from({length:10000},(_,i)=>new Proxy({x:i===0?null:42,y:'hello'}, {get(target,key){reads++;return target[key];}}));
 assert.deepEqual(tableColumnKinds(['x','y'],rows,{x:'DOUBLE',y:'VARCHAR'}),{x:'numeric',y:'text'});
 assert.equal(reads,0);
 assert.deepEqual(tableColumnKinds(['x','y'],rows,{}),{x:'numeric',y:'text'});
 assert.equal(reads,3);
});

test('unconfigured views reuse rows; sorting a no-filter view never mutates its source', () => {
 const rows=[{x:3},{x:1},{x:2}];
 assert.equal(applyTableView(rows,emptyTableView),rows);
 assert.deepEqual(applyTableView(rows,nextTableSort(emptyTableView,'x')).map(row=>row.x),[1,2,3]);
 assert.deepEqual(rows.map(row=>row.x),[3,1,2]);
});
