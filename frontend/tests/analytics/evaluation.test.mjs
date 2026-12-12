import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
import {injectAdditionalModule,generatedAnalysisCatalog} from './catalogTestSupport.mjs';
const source=await readFile(new URL('../../src/features/analytics/evaluation.ts',import.meta.url),'utf8');
const js=ts.transpileModule(injectAdditionalModule(source),{compilerOptions:{module:ts.ModuleKind.ESNext}}).outputText;
const {evaluationView}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
test('training and holdout use recorded evidence, never metric names',()=>{
 const training=evaluationView({method:'regression',evaluation:{evaluation_kind:'training',split:'resubstitution',train_rows:12,test_rows:12,seed:0,actual_test_fraction:.5,assumption_status:'unverified_assumptions'}});
 assert.equal(training.label,'Training-data evaluation');assert.equal(training.legacy,false);
 assert.ok(training.facts.some(f=>f.label==='Random seed'&&f.value===0));
 assert.ok(training.facts.some(f=>f.value==='Independence not specified'));
 assert.ok(!training.facts.some(f=>f.label==='Actual holdout'));
 const holdout=evaluationView({method:'ridge',evaluation:{evaluation_kind:'holdout',split:'random_holdout',train_rows:60,test_rows:40,actual_test_fraction:.4}});
 assert.equal(holdout.label,'Holdout evaluation');assert.ok(holdout.facts.some(f=>f.label==='Actual holdout'&&f.value===.4));
});
test('legacy results are explicitly unknown and descriptive results add no irrelevant UI',()=>{
 assert.equal(evaluationView({method:'regression'}).legacy,true);
 assert.equal(evaluationView({method:'regression_compare',evaluation:{split:'independent_random_holdout',seed:42}}).legacy,true);
 assert.equal(evaluationView({method:'descriptive'}),null);
});
test('unvalidated Cox fit and invalid receipt values do not imply a holdout',()=>{
 const view=evaluationView({method:'cox_ph',evaluation:{evaluation_kind:'fitted_without_validation',split:'none',train_rows:100,test_rows:0,seed:null,actual_test_fraction:NaN,requested_test_fraction:4}});
 assert.equal(view.label,'Fitted without validation');
 assert.ok(view.facts.some(f=>f.label==='Evaluation rows'&&f.value===0));
 assert.ok(!view.facts.some(f=>f.label==='Random seed'||f.format==='percent'));
});

test('joint-input labels distinguish geometry from unknown, never confidence',async()=>{
 const source=await readFile(new URL('../../src/features/analytics/inputSupport.ts',import.meta.url),'utf8');
 const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext}}).outputText;
 const {supportLabel,supportReason,supportFields,supportTable,jointSupportNote}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
 assert.equal(supportLabel('outside'),'Outside joint-input summary');
 assert.equal(supportLabel('within_summary'),'Within joint-input summary');
 assert.equal(supportLabel(undefined),'Joint-input support unknown');
 assert.deepEqual(supportFields(undefined),{support_status:'unknown',support_reason:'not_recorded',support_distance:null});
 assert.match(supportReason('rank_deficient'),/prevent a full joint assessment/);
 assert.match(jointSupportNote,/not prediction confidence/);
 const raw={title:'Scenario prediction',columns:['value','support_status','support_reason','support_distance'],rows:[{value:3,support_status:'outside',support_reason:'outside_training_subspace',support_distance:4}]};
 const shown=supportTable(raw,key=>'translated:'+key);
 assert.equal(shown.rows[0]['translated:Input combination'],'translated:Outside joint-input summary');
 assert.equal(raw.rows[0].support_status,'outside');
 assert.equal(shown.rows[0].value,3);
 const unrelated=supportTable({...raw,title:'Correlation coefficients'},key=>'translated:'+key);
 assert.equal(unrelated.rows[0].support_status,'outside');
});

test('additional classifier and regression results expose server-recorded evaluation evidence',()=>{
 const supervised=Object.entries(generatedAnalysisCatalog.additional_methods).filter(([,spec])=>['classification','regression'].includes(spec.family));
 assert.ok(supervised.some(([method])=>method==='gam'));
 assert.ok(supervised.some(([method])=>method==='poisson_regression'));
 for(const [method,spec] of supervised){
  const view=evaluationView({method,evaluation:{evaluation_kind:'holdout',split:'random_holdout',train_rows:75,test_rows:25,seed:3,actual_test_fraction:.25}});
  assert.equal(view.label,'Holdout evaluation',method);
  assert.ok(view.facts.some(f=>f.label==='Evaluation rows'&&f.value===25),method);
 }
 for(const method of ['arima','sarima','holt_winters','ets','garch','prophet','linear_programming','mutual_information']){
  const view=evaluationView({method});
  assert.equal(view,null,method);
 }
});
