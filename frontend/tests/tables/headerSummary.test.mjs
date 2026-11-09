import test from 'node:test';
import assert from 'node:assert/strict';
import {loadTableModule} from './tableModule.mjs';
const {summarizeHeader,summarySelection,summaryTick}=await loadTableModule('headerSummary');
test('header histograms retain bounds, constants, missing and invalid values',()=>{
 const data=summarizeHeader([0,1,2,3,4,5,6,7,8,null,Infinity],'numeric');
 assert.equal(data.bins.reduce((n,b)=>n+b.count,0),9);
 assert.equal(data.bins[0].lower,0);assert.equal(data.bins.at(-1).upper,8);
 assert.equal(data.missing_count,1);assert.equal(data.invalid_count,1);
 assert.deepEqual(summarizeHeader([2,2],'numeric').bins,[{lower:2,upper:2,count:2,upper_inclusive:true}]);
 const extreme=summarizeHeader([-1e308,0,1e308],'numeric');
 assert.equal(extreme.status,'unavailable');assert.equal(extreme.valid_count,3);assert.deepEqual(extreme.bins,[]);
 assert.equal(summarizeHeader([null],'numeric').valid_count,0);
});
test('categorical summaries bound output without losing tail or missing counts',()=>{
 const values=['a','a',...Array.from({length:14},(_,i)=>'other_'+i),null];
 const data=summarizeHeader(values,'text');assert.equal(data.categories.length,10);
 assert.equal(data.categories[0].value,'a');assert.equal(data.categories[0].count,2);
 assert.equal(data.categories.reduce((n,b)=>n+b.count,0)+data.other_count+data.missing_count,17);
});

test('numeric brushing snaps bounds, reverses and preserves a strict upper bound',()=>{
 const data=summarizeHeader([0,1,2,3,4,5,6,7,8],'numeric');
 assert.deepEqual(summarySelection('x',data,2,0),[{column:'x',operator:'gte',value:'0'},{column:'x',operator:'lt',value:'3'}]);
 assert.equal(summarySelection('x',data,7)[1].operator,'lte');
 assert.equal(summarySelection('x',data,99).length,0);
 assert.equal(summaryTick(10000,'en'),'10K');
});
test('category dragging selects only the displayed top ten values',()=>{
 const data=summarizeHeader(Array.from({length:15},(_,i)=>'category'+i),'text');
 assert.equal(data.categories.length,10);assert.equal(data.other_count,5);
 const selected=summarySelection('c',data,0,2)[0];
 assert.equal(selected.operator,'in');assert.deepEqual(selected.values,data.categories.slice(0,3).map(item=>item.value));
 assert.deepEqual(summarySelection('c',data,10),[]);
 const page=summarizeHeader(Array.from({length:100},(_,i)=>'category'+i),'text',{search:'category9',offset:0});
 assert.equal(page.category_total,11);assert.equal(page.categories.length,11);
});

test('precise server bounds remain exact request strings when plotted coordinates coincide',()=>{
 const data={kind:'numeric',bins:[{lower:.1,upper:.1,filter_lower:'0.10000000000000000001',filter_upper:'0.10000000000000000003',upper_inclusive:true,count:3}]};
 assert.deepEqual(summarySelection('amount',data,0,0),[{column:'amount',operator:'gte',value:'0.10000000000000000001'},{column:'amount',operator:'lte',value:'0.10000000000000000003'}]);
 const large={kind:'numeric',bins:[{lower:9007199254740992,upper:9007199254740992,filter_lower:'9007199254740992',filter_upper:'9007199254740993',upper_inclusive:true,count:2}]};
 assert.equal(summarySelection('id',large,0,0)[1].value,'9007199254740993');
});

test('typed local preview histogram bounds and selection match exact string values',()=>{
 const values=['0.10000000000000000001','0.10000000000000000002'];const summary=summarizeHeader(values,'numeric');
 assert.equal(summary.valid_count,2);assert.equal(summary.bins[0].count,2);assert.equal(summary.bins[0].filter_lower,values[0]);assert.equal(summary.bins[0].filter_upper,values[1]);
 assert.equal(summarySelection('n',summary,0)[1].value,values[1]);
});

 test('local numeric summaries reject unrepresentable coordinates without inventing invalid rows or bins',()=>{
 for(const values of [['1e-400','2e-400'],['3.4e308','1'],[-1.6e308,1.6e308]]){
  const data=summarizeHeader(values,'numeric');
  assert.equal(data.status,'unavailable');assert.equal(data.valid_count,2);assert.equal(data.invalid_count,0);
  assert.deepEqual(data.bins,[]);assert.match(data.reason,/cannot represent/);assert.deepEqual(summarySelection('n',data,0),[]);
 }
 const zeros=summarizeHeader(['0e-400','-0e-999',0],'numeric');
 assert.equal(zeros.status,'ready');assert.equal(zeros.valid_count,3);assert.equal(zeros.bins.length,1);assert.equal(zeros.bins[0].count,3);
 const ordinary=summarizeHeader(['0','1','2','3','4','5','6','7','8'],'numeric');
 assert.equal(ordinary.status,'ready');assert.equal(ordinary.bins.reduce((n,b)=>n+b.count,0),9);
 const large=summarizeHeader([1e308,1.2e308,1.6e308],'numeric');
 assert.equal(large.status,'ready');assert.ok(large.bins.every(b=>Number.isFinite(b.lower)&&Number.isFinite(b.upper)));assert.equal(large.bins.reduce((n,b)=>n+b.count,0),3);
 });
