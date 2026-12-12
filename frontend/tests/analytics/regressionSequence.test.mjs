import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';

async function load(path){
  const source=await readFile(new URL(`../../src/features/analytics/${path}.ts`,import.meta.url),'utf8');
  const compiled=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
  return import('data:text/javascript;base64,'+Buffer.from(compiled).toString('base64'));
}
const {regressionSequenceSetup,residualDiagnostic}=await load('guidance/regressionSequenceState');
const {excludeRecommendationColumn,recommendedSelection,validationChoices}=await load('recommendationSelection');

test('screening keeps the outcome separate and hands the reviewed predictors to regression in order',()=>{
  const numeric=['extra','expense','income','customers','outcome'];
  const requested={features:['customers','outcome','removed','expense','income','expense'],target:'outcome'};
  const correlation=regressionSequenceSetup('correlation',requested,numeric);
  assert.deepEqual(correlation,{features:['customers','expense','income'],target:''});
  const vif=regressionSequenceSetup('vif',{features:correlation.features,target:requested.target},numeric);
  assert.deepEqual(vif,correlation);
  const regression=regressionSequenceSetup('regression',{features:vif.features.filter(name=>name!=='income'),target:requested.target},numeric);
  assert.deepEqual(regression,{features:['customers','expense'],target:'outcome'});
});

test('direct entry waits for explicit predictors and honors a one-predictor regression',()=>{
  const numeric=['outcome','predictor'];
  assert.deepEqual(regressionSequenceSetup('correlation',{target:'outcome'},numeric),{features:[],target:''});
  assert.deepEqual(regressionSequenceSetup('regression',{target:'outcome'},numeric),{features:[],target:'outcome'});
  assert.deepEqual(regressionSequenceSetup('regression',{features:['predictor'],target:'outcome'},numeric),{features:['predictor'],target:'outcome'});
  assert.deepEqual(regressionSequenceSetup('regression',{features:['predictor'],target:'removed'},numeric),{features:['predictor'],target:''});
});

test('screening reserves the outcome in recommendation evidence, selection and validation alternatives',()=>{
  const response={
    selected:['outcome','expense'],
    candidates:[
      {column:'outcome',eligible:true,reasons:['high_coverage']},
      {column:'expense',eligible:true,reasons:[]},
      {column:'customers',eligible:true,reasons:[]},
      {column:'internal_id',eligible:false,reasons:['identifier']},
    ],
  };
  const filtered=excludeRecommendationColumn(response,'outcome');
  assert.deepEqual(filtered.candidates[0],{column:'outcome',eligible:false,reasons:['high_coverage','role_column']});
  assert.deepEqual(filtered.selected,['expense','customers']);
  assert.deepEqual(response.selected,['outcome','expense']);
  const next=recommendedSelection(filtered.selected,[],2,2,false);
  const eligible=filtered.candidates.filter(candidate=>candidate.eligible).map(candidate=>candidate.column);
  assert.deepEqual(validationChoices(next,eligible,2,true),[['expense','customers']]);
  assert.equal(recommendedSelection(excludeRecommendationColumn({...response,candidates:response.candidates.slice(0,2)},'outcome').selected,[],2,2,false),null);
});

test('diagnostic handoff prefers a recorded available residual view and can expose its recorded failure',()=>{
  assert.equal(residualDiagnostic({diagnostics:{residual_vs_fitted:{status:'available'},residual_qq:{status:'available'}}}),'residual_vs_fitted');
  assert.equal(residualDiagnostic({diagnostics:{residual_vs_fitted:{status:'unavailable'},residual_qq:{status:'available'}}}),'residual_qq');
  assert.equal(residualDiagnostic({diagnostics:{residual_vs_fitted:{status:'unavailable'}}}),'residual_vs_fitted');
  assert.equal(residualDiagnostic({diagnostics:{roc:{status:'available'}}}),undefined);
});
