import {useState} from 'react';
import {t,tr} from '../../../i18n';
import type {AnalysisResult,Dataset,DiagnosticKey} from '../../../types';
import {ExplainedButton} from '../../inputs/ExplainedButton';
import {SelectField} from '../../inputs/SelectField';
import {regressionSequenceSteps,residualDiagnostic,type RegressionSequenceInputs,type RegressionSequenceMethod} from './regressionSequenceState';
import './regressionSequence.css';

const [correlation,vif,regression,diagnostics]=regressionSequenceSteps;
type SequenceLaunch=(method:RegressionSequenceMethod,inputs:RegressionSequenceInputs)=>void;
type MethodReason=(method:RegressionSequenceMethod)=>string|undefined;

export function RegressionSequenceGuide({dataset,reason,onLaunch}:{dataset:Dataset|null;reason:MethodReason;onLaunch:SequenceLaunch}){
  const [target,setTarget]=useState('');
  const numeric=dataset?.columns.filter(column=>column.numeric)||[];
  const outcome=numeric.some(column=>column.name===target)?target:'';
  const predictorCount=numeric.filter(column=>column.name!==outcome).length;
  const screeningReason=predictorCount<2?t('Screening needs at least two numeric predictors besides the outcome.'):undefined;
  function launch(method:RegressionSequenceMethod){onLaunch(method,{target:outcome});}
  return <section className="panel regression-sequence regression-sequence-guide" aria-label={t('Regression workflow')}>
    <div>
      <h2>{t('Regression workflow')}</h2>
      <p>{t('Explore candidate predictors, fit a model, then check how it behaves. Review the inputs before running each analysis.')}</p>
    </div>
    <ol className="regression-sequence-plan">{regressionSequenceSteps.map(step=><li key={step.id}><strong>{t(step.label)}</strong><p>{t(step.reason)}</p></li>)}</ol>
    {dataset&&<SelectField searchable label={t('Optional outcome for regression (Y)')} value={outcome} onChange={setTarget} empty={t('Choose later in regression')} options={numeric.map(column=>({value:column.name,label:column.name}))}/>}
    <div className="button-row">
      <ExplainedButton className="button primary" reason={reason('correlation')||screeningReason} onClick={()=>launch('correlation')}>{t('Start with the correlation matrix')}</ExplainedButton>
      <ExplainedButton className="button" reason={reason('vif')||screeningReason} onClick={()=>launch('vif')}>{t('Go straight to VIF')}</ExplainedButton>
      <ExplainedButton className="button" reason={reason('regression')} onClick={()=>launch('regression')}>{t('Go straight to linear regression')}</ExplainedButton>
    </div>
  </section>;
}

export function RegressionSequenceStep({method,target,result,diagnosticKey,reason,onLaunch,onDiagnostic,compact=false}:{method:RegressionSequenceMethod;target:string;result?:AnalysisResult;diagnosticKey:string;reason:MethodReason;onLaunch:SequenceLaunch;onDiagnostic:(key:DiagnosticKey)=>void;compact?:boolean}){
  const active=diagnosticKey?'diagnostics':method;
  const current=regressionSequenceSteps.find(step=>step.id===active);
  const next=method==='correlation'?vif:method==='vif'?regression:diagnostics;
  const residual=result&&method==='regression'?residualDiagnostic(result):undefined;
  function launch(destination:RegressionSequenceMethod){
    if(result)onLaunch(destination,{target,features:result.parameters.features});
  }
  return <section className="regression-sequence regression-sequence-step" aria-label={t('Regression workflow')}>
    <ol className="regression-sequence-trail" aria-label={t('Regression workflow')}>{regressionSequenceSteps.map(step=><li key={step.id} aria-current={step.id===active?'step':undefined}>{t(step.label)}</li>)}</ol>
    {!compact&&(!result||diagnosticKey)&&current&&<p>{t(current.reason)}</p>}
    {!compact&&target&&method!=='regression'&&<p>{tr`The regression outcome (Y) is ${target}.`}</p>}
    {result&&!diagnosticKey&&(!compact||method==='regression'&&!residual)&&<p>{t(method==='regression'&&!residual?'Residual diagnostics were not recorded for this run.':next.reason)}</p>}
    {result&&!diagnosticKey&&(next.id!=='diagnostics'||residual)&&<div className="button-row">
      {next.id==='vif'&&<ExplainedButton className="button" reason={reason('vif')} onClick={()=>launch('vif')}>{t('Continue to VIF')}</ExplainedButton>}
      {next.id==='regression'&&<ExplainedButton className="button" reason={reason('regression')} onClick={()=>launch('regression')}>{t('Continue to linear regression')}</ExplainedButton>}
      {next.id==='vif'&&<ExplainedButton className="text-button" reason={reason('regression')} onClick={()=>launch('regression')}>{t('Skip to linear regression')}</ExplainedButton>}
      {residual&&<button type="button" className="button" onClick={()=>onDiagnostic(residual)}>{t('Open residual diagnostics')}</button>}
    </div>}
  </section>;
}
