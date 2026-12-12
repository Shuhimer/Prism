import assert from 'node:assert/strict';
import test from 'node:test';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';

const load=async path=>ts.transpileModule(await readFile(new URL(path,import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const url=source=>'data:text/javascript;base64,'+Buffer.from(source).toString('base64');
const contract=url(await load('../../src/features/charts/builderContract.ts'));
const {chartQueryKey}=await import(contract);
const source=await load('../../src/features/dashboards/activeSelections.ts');
const {validDashboardSelections}=await import(url(source.replace("'../charts/builderContract'",JSON.stringify(contract))));
const config={kind:'bar',x:'region',y:'revenue',aggregation:'sum'};
const widget=(id,extra={})=>({id,datasetId:'sales',config,...extra});
const selection=(id,extra={})=>({widgetId:id,datasetId:'sales',signature:chartQueryKey(config),selection:{label:'East',conditions:[{column:'region',operator:'in',values:['East']}]},...extra});

test('only current source datasets and queries can contribute dashboard selections',()=>{
  const widgets=[widget('current'),widget('moved',{datasetId:'other'}),widget('edited',{config:{...config,y:'profit'}}),widget('shelf',{placed:false})];
  const current=selection('current',{paused:true});
  const agent=selection('agent-filter:sales',{signature:'agent'});
  const selections=[current,selection('moved'),selection('edited'),selection('shelf'),selection('deleted'),agent];
  assert.deepEqual(validDashboardSelections(widgets,selections),[current,agent]);
  assert.equal(selections.length,6,'validation leaves the stored state untouched');
});

test('presentation edits preserve selections and editing another source drops stale dataset selections',()=>{
  const stale=selection('changed');
  const kept=selection('kept');
  const widgets=[widget('changed',{datasetId:'replacement'}),widget('kept',{config:{...config,title:'New title',color:'#ff0000'}})];
  const valid=validDashboardSelections(widgets,[stale,kept]);
  const next=[...valid.filter(item=>item.widgetId!=='kept'),selection('kept')];
  assert.deepEqual(next.map(item=>item.widgetId),['kept']);
  assert.deepEqual(valid,[kept]);
});
