import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';

const source=await readFile(new URL('../../src/features/analytics/analysisFollowUps.ts',import.meta.url),'utf8');
const compiled=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {analysisFollowUps}=await import('data:text/javascript;base64,'+Buffer.from(compiled).toString('base64'));

const numeric=['measure_a','measure_b','target'];
const dataset={columns:[...numeric.map(name=>({name,numeric:true})),{name:'cohort',numeric:false}]};
const config=(method,patch={})=>({method,features:[],target:'',group:'',order_column:'',order_columns:[],event_column:'',k:3,eps:.7,min_samples:5,contamination:.05,correlation:'pearson',...patch});
const result=(method,parameters)=>({method,parameters:config(method,parameters),tables:[],metrics:[],plot:null,notes:[],source_rows:100,used_rows:100,dropped_rows:0});
const limit=method=>method==='vif'?30:method==='normality'?30:method==='qq'?30:0;

test('descriptive follow-up keeps only recorded numeric columns and clears unrelated roles',()=>{
 const [next]=analysisFollowUps(result('descriptive',{features:['measure_a','cohort'],target:'target',group:'cohort'}),dataset,['normality'],false,limit);
 assert.equal(next.method,'normality');
 assert.deepEqual(next.config.features,['measure_a']);
 assert.equal(next.config.target,'');
 assert.equal(next.config.group,'');
});

test('normality follow-up offers Q-Q inspection with the same measured columns',()=>{
 const [next]=analysisFollowUps(result('anderson_normality',{features:['measure_a','measure_b']}),dataset,['qq'],false,limit);
 assert.equal(next.method,'qq');
 assert.deepEqual(next.config.features,['measure_a','measure_b']);
});

test('correlation follow-up offers VIF for the same predictor set',()=>{
 const [next]=analysisFollowUps(result('correlation',{features:['measure_a','measure_b']}),dataset,['vif'],false,limit);
 assert.equal(next.method,'vif');
 assert.deepEqual(next.config.features,['measure_a','measure_b']);
 assert.equal(next.config.target,'');
});

test('regression follow-up preserves predictors and clears the prior outcome role',()=>{
 const [next]=analysisFollowUps(result('ridge',{features:['measure_a','measure_b'],target:'target'}),dataset,['vif'],false,limit);
 assert.equal(next.method,'vif');
 assert.deepEqual(next.config.features,['measure_a','measure_b']);
 assert.equal(next.config.target,'');
 assert.equal(next.config.tuning,undefined);
 assert.equal(next.config.hyperparameters,undefined);
});

test('families without a justified automatic next test get a generic choice, and guided sequences avoid duplication',()=>{
 for(const method of ['logistic_classification','kmeans','kaplan_meier','mcnemar','arima','anova']){
  const [next]=analysisFollowUps(result(method,{features:['measure_a'],target:'target',group:'cohort',event_column:'cohort',order_column:'measure_b'}),dataset,['qq','vif'],false,limit);
  assert.equal(next.method,undefined,method);
  assert.equal(next.id,'general',method);
 }
 assert.deepEqual(analysisFollowUps(result('descriptive',{features:['measure_a']}),dataset,['normality'],true,limit),[]);
});

test('unavailable specific follow-ups fall back to the generic method chooser',()=>{
 const [next]=analysisFollowUps(result('correlation',{features:['measure_a','measure_b']}),dataset,[],false,limit);
 assert.equal(next.id,'general');
});

test('specific follow-up respects the actual target method limit and clears unrelated options',()=>{
 const tooWide=Array.from({length:31},(_,index)=>`measure_${index}`);
 const wideDataset={columns:tooWide.map(name=>({name,numeric:true}))};
 const [generic]=analysisFollowUps(result('descriptive',{features:tooWide}),wideDataset,['normality'],false,limit);
 assert.equal(generic.id,'general');
 const [next]=analysisFollowUps(result('regression',{features:['measure_a','measure_b'],target:'target',hyperparameters:{seed:99},algorithm_parameters:{neighbors:4},scenario_run_id:'old'}),dataset,['vif'],false,limit);
 assert.equal(next.method,'vif');
 assert.equal(next.config.hyperparameters,undefined);
 assert.equal(next.config.algorithm_parameters,undefined);
 assert.equal(next.config.scenario_run_id,undefined);
});

test('result view mounts contextual follow-ups without replacing existing guided steps or history',async()=>{
 const source=await readFile(new URL('../../src/Analysis.tsx',import.meta.url),'utf8');
 assert.match(source,/storedResult&&<AnalysisFollowUps/);
 assert.match(source,/guided=\{!!workflow\|\|!!sequence\}/);
 assert.match(source,/onSelect=\{applyAnalysisFollowUp\}/);
 assert.match(source,/onRestored\?\.\(next\.method\)/,'cross-category method selection updates the parent category in place');
 assert.match(source,/ToolbarDisclosure[^]*저장된 분석 실행/);
});
