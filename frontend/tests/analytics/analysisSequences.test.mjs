import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';

async function load(path){
  const source=await readFile(new URL(`../../src/features/analytics/guidance/${path}.ts`,import.meta.url),'utf8');
  const compiled=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
  return import('data:text/javascript;base64,'+Buffer.from(compiled).toString('base64'));
}

const {nextSequence,sequenceMethod}=await load('analysisSequencesState');

test('descriptive workflow checks normality only after the descriptive result',()=>{
  const first={kind:'descriptive',step:0};
  assert.equal(sequenceMethod(first),'descriptive');
  const next=nextSequence(first,{method:'descriptive',features:['height','weight'],target:'',group:'',order_column:''});
  assert.equal(sequenceMethod(next),'normality');
  assert.deepEqual(next.features,['height','weight']);
  assert.equal(next.step,1);
});

test('comparison workflow maps each declared study design to its corresponding test',()=>{
  const cases=[
    ['two_groups','ttest'],
    ['many_groups','anova'],
    ['paired','paired_t'],
  ];
  for(const [design,expected] of cases){
    const first={kind:'comparison',design,step:0};
    assert.equal(sequenceMethod(first),'descriptive');
    const next=nextSequence(first,{method:'descriptive',features:['score'],target:'',group:'cohort',order_column:''});
    assert.equal(sequenceMethod(next),expected,`${design} comparison`);
    assert.equal(next.group,'cohort');
  }
});

test('time workflow can continue from decomposition or start directly at forecasting',()=>{
  const explore={kind:'time',step:0};
  assert.equal(sequenceMethod(explore),'seasonal_decompose');
  const forecast=nextSequence(explore,{method:'seasonal_decompose',features:['visits'],target:'',group:'',order_column:'week'});
  assert.equal(sequenceMethod(forecast),'autoregression');
  assert.equal(forecast.order_column,'week');
  assert.equal(sequenceMethod({...explore,step:1}),'autoregression');
});

test('guide offers all three workflows and renders a next-step action only after a result',async()=>{
  const source=await readFile(new URL('../../src/features/analytics/guidance/AnalysisSequences.tsx',import.meta.url),'utf8');
  const compact=source.replace(/\s+/g,'');
  for(const [kind,label] of [['descriptive','Descriptive workflow'],['comparison','Group comparison workflow'],['time','Time series workflow']]){
    assert.match(source,new RegExp(`${kind}:'${label}'`));
  }
  assert.match(source,/\[\s*'descriptive'\s*,\s*'comparison'\s*,\s*'regression'\s*,\s*'time'\s*\]/,'all four workflows have visible navigation buttons');
  assert.ok(source.includes('workflow-chooser')&&source.includes('role="group"'),'workflow buttons have a labeled group');
  assert.ok(source.includes('aria-pressed='),'the selected workflow is exposed accessibly');
  assert.match(source,/initialKind\s*=\s*'descriptive'/,'the default workflow is descriptive');
  assert.ok(compact.includes('hasResult&&sequence.step===0'),'the next step is gated on a completed result');
  assert.ok(source.includes('Continue to the next step'));
  assert.ok(source.includes('Go straight to forecasting'));
});

test('guide launch is carried into analysis and the result view exposes continuation',async()=>{
  const compact=async path=>(await readFile(new URL(path,import.meta.url),'utf8')).replace(/\s+/g,'');
  const guide=await compact('../../src/features/analytics/guidance/AnalysisGuide.tsx');
  const workspace=await compact('../../src/WorkspaceApp.tsx');
  const analysis=await compact('../../src/Analysis.tsx');
  assert.ok(guide.includes('initialKind={sequenceKind}')&&guide.includes('initialDesign={comparisonDesign}')&&guide.includes('onLaunch={onAnalysisSequence}'),'the guide passes context-derived defaults and workflow launches');
  assert.ok(workspace.includes('launchAnalysisSequence=(workflow:AnalysisSequence)'),'the app handles workflow launches');
  assert.ok(workspace.includes('initialAnalysisSequence={currentAnalysisLaunch?.workflow}'),'the selected workflow is passed into analysis');
  assert.ok(analysis.includes('storedResult&&workflow&&<AnalysisSequenceStep'),'a completed result restores the workflow continuation');
});
