import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';

const compile=source=>ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const load=async path=>import('data:text/javascript;base64,'+Buffer.from(compile(await readFile(new URL(path,import.meta.url),'utf8'))).toString('base64'));
const contractURL='data:text/javascript;base64,'+Buffer.from(compile(await readFile(new URL('../../src/features/charts/builderContract.ts',import.meta.url),'utf8'))).toString('base64');
const batchSource=await readFile(new URL('../../src/features/charts/batchCharts.ts',import.meta.url),'utf8');
const batch=await import('data:text/javascript;base64,'+Buffer.from(compile(batchSource.replace("'./builderContract'",JSON.stringify(contractURL)))).toString('base64'));
const {recommendedSelection,validationChoices}=await load('../../src/features/analytics/recommendationSelection.ts');

test('builder selection builds shared-X multi-Y templates and arbitrary chart collections, scoped to one dataset',()=>{
 const dataset={id:'d1',columns:[{name:'region',numeric:false,dtype:'VARCHAR'},{name:'revenue',numeric:true,dtype:'FLOAT'},{name:'date',numeric:false,dtype:'DATE'}]};
 const base={kind:'line',title:'Sales',x:'date',y:'revenue',aggregation:'count',x_type:'time',time_unit:'month',time_zone:'America/Los_Angeles',measures:['revenue']};
 const multiY=batch.builderSelectionCharts({scope:'d1:line',names:['revenue','date']},dataset,base);
 assert.deepEqual(multiY.map(chart=>chart.x),['date','date']);
 assert.deepEqual(multiY.map(chart=>chart.y),['revenue','date']);
 assert.deepEqual(multiY.map(chart=>chart.x_type),['time','time']);
 assert.deepEqual(multiY.map(chart=>chart.time_unit),['month','month']);
 assert.deepEqual(multiY.map(chart=>chart.time_zone),['America/Los_Angeles','America/Los_Angeles']);
 const custom=[{...base,title:'By region',x:'region'},{...base,title:'Over time',x:'date',kind:'bar'}];
 const selection=batch.builderProposalSelection(custom,'d1');
 assert.equal(selection.scope,'d1');assert.equal(selection.active_index,0);
 assert.deepEqual(batch.builderSelectionCharts(selection,dataset,base),custom);
 assert.notEqual(batch.builderSelectionCharts(selection,dataset,base)[0],custom[0]);
 assert.deepEqual(batch.builderSelectionCharts(selection,{...dataset,id:'d2'},base),[]);
 assert.throws(()=>batch.builderProposalSelection(custom,'d1',['d1','d2']),/mixed-dataset/);
 assert.throws(()=>batch.builderProposalSelection(Array(101).fill(base),'d1'),/1 to 100/);
});

test('preview keys survive clones and presentation edits while disambiguating duplicate identities',()=>{
 const charts=[
  {kind:'bar',x:'region',y:'revenue',title:'A',color:'#111'},
  {kind:'line',x:'region',y:'revenue',title:'B',color:'#222'},
  {kind:'bar',x:'region',y:'revenue',title:'C',color:'#333'},
  {kind:'bar',x:'region',y:'count',title:'D',color:'#444'}
 ];
 const keys=batch.batchPreviewKeys(charts);
 assert.equal(new Set(keys).size,charts.length);
 assert.deepEqual(batch.batchPreviewKeys(charts.map(chart=>({...chart,title:`Edited ${chart.title}`,color:'#abc'}))),keys);
 assert.deepEqual(batch.batchPreviewKeys(charts.map(chart=>JSON.parse(JSON.stringify(chart)))),keys);
 assert.notEqual(keys[0],keys[1]);
 assert.notEqual(keys[0],keys[2]);
 assert.notEqual(batch.batchPreviewKeys([{...charts[0],aggregation:'mean'}])[0],keys[0]);
});

test('comparison tracks use actual content width and preserve wider manual preferences',()=>{
 assert.equal(batch.batchColumnCount(735,2,'auto'),1);
 assert.equal(batch.batchColumnCount(736,2,'auto'),2);
 assert.equal(batch.batchColumnCount(736,1,'auto'),1);
 assert.equal(batch.batchColumnCount(390,8,'4'),1);
 assert.equal(batch.batchColumnCount(691,8,'4'),2);
 assert.equal(batch.batchColumnCount(928,8,'4'),4);
});

test('batch Y columns respect kind and aggregation compatibility and emitted configs preserve shared X',()=>{
 const dataset={columns:[{name:'region',numeric:false,dtype:'VARCHAR'},{name:'revenue',numeric:true,dtype:'FLOAT'},{name:'date',numeric:false,dtype:'DATE'}]};
 assert.deepEqual([...batch.batchChartKinds],['scatter','bubble','density2d','line','area','bar','horizontal','stacked','grouped','percent_stacked','stacked_area','multi_line']);
 for(const kind of ['scatter','bubble','density2d'])assert.deepEqual(batch.batchColumns(dataset,{kind,aggregation:'sum'}),['revenue','date']);
 assert.deepEqual(batch.batchColumns(dataset,{kind:'bar',aggregation:'sum'}),['revenue']);
 assert.deepEqual(batch.batchColumns(dataset,{kind:'bar',aggregation:'count'}),['region','revenue','date']);
 assert.deepEqual(batch.batchColumns({columns:[{name:'when',numeric:false,dtype:'TIMESTAMP'},{name:'text',numeric:false,dtype:'VARCHAR'}]},{kind:'scatter',aggregation:'sum'}),['when']);
 assert.deepEqual(batch.batchColumns(null,{kind:'scatter',aggregation:'sum'}),[]);
 const base={kind:'line',title:'Revenue',x:'date',y:'revenue',x_type:'time',time_unit:'quarter',time_zone:'UTC',measures:['other']};
 const configs=batch.batchConfigs(base,['revenue','date','revenue','missing'],['revenue','date']);
 assert.deepEqual(configs.map(config=>config.x),['date','date']);
 assert.deepEqual(configs.map(config=>config.y),['revenue','date']);
 assert.deepEqual(configs.map(config=>config.measures),[[],[]]);
 assert.notEqual(configs[0],base);assert.notEqual(configs[0],configs[1]);
 assert.equal(configs[0].title,'Revenue · revenue');assert.deepEqual(configs.map(config=>config.x_type),['time','time']);
 assert.deepEqual(configs.map(config=>config.time_unit),['quarter','quarter']);
 assert.deepEqual(configs.map(config=>config.time_zone),['UTC','UTC']);
 const filtered=batch.batchConfigs({...base,filters:[{column:'region',operator:'eq',value:'west'}],y_type:'log'},['date'],['date'])[0];
 assert.deepEqual(filtered.filters,[{column:'region',operator:'eq',value:'west'}]);
 assert.equal(filtered.y_type,'log');
 assert.equal(batch.batchConfigs({...base,title:'T'.repeat(130)},['date'],['date'])[0].title.length,120);
 const names=Array.from({length:batch.MAX_BATCH_CHARTS+5},(_,i)=>`y${i}`);
 const bounded=batch.batchConfigs(base,names,names);
 assert.equal(bounded.length,batch.MAX_BATCH_CHARTS);assert.equal(bounded.at(-1).y,'y99');
});

test('recommendation selection honors backend order, minimum and maximum bounds, add/replace modes, and invalid results',()=>{
 assert.deepEqual(recommendedSelection(['c','a','b'],['z'],1,2,false),['c','a']);
 assert.deepEqual(recommendedSelection(['c','a'],['z'],1,3,true),['z','c','a']);
 assert.deepEqual(recommendedSelection(['c','a'],['z'],1,2,true),['z','c']);
 assert.equal(recommendedSelection(['c','a','b'],[],2,4,false,1),null);
 assert.equal(recommendedSelection(['c','a','b'],[],1,2,false,99),null);
 assert.deepEqual(recommendedSelection(['c','a','b'],['z','c','z'],1,5,true),['z','c','a','b']);
 assert.equal(recommendedSelection([],['z'],1,3,false),null);
 assert.equal(recommendedSelection(['c'],[],2,4,false),null);
 assert.equal(recommendedSelection(['c','a'],['z'],1,0,true),null);
 assert.equal(recommendedSelection(['c','a'],['z'],1,-1,true),null);
});

test('unsafe recommendation counts do not create oversized or malformed selections',()=>{
 assert.equal(recommendedSelection(['c','a'],[],1,2,false,Number.NaN),null);
 assert.equal(recommendedSelection(['c','a'],[],1,2,false,Number.POSITIVE_INFINITY),null);
 assert.equal(recommendedSelection(['c','a'],[],1,2,false,Number.NEGATIVE_INFINITY),null);
});

test('an automatically named multi-chart uses the measure on each card',()=>{
 const template={kind:'line',x:'day',y:'revenue',title:'Revenue by day',auto_title:true};
 const format=chart=>({...chart,title:`Sum of ${chart.y} by ${chart.x}`});
 const charts=batch.batchConfigs(template,['revenue','profit'],['revenue','profit'],format);
 assert.deepEqual(charts.map(c=>c.title),['Sum of revenue by day','Sum of profit by day']);
 assert.ok(charts.every(c=>c.auto_title));
});

test('overlapping missing values can fall back to a screened subset without replacing explicit choices',()=>{
 const ranked=['a','b','c','d'];
 assert.deepEqual(validationChoices(ranked, ranked, 2, true), [ranked,['a','b'],['b','c'],['c','d']]);
 assert.deepEqual(validationChoices(ranked, ranked, 2, false), [ranked]);
});
