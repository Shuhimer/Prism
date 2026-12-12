import {useState} from 'react';
import {t} from '../../../i18n';
import type {AnalysisConfig,AnalysisMethod} from '../../../types';
import {ExplainedButton} from '../../inputs/ExplainedButton';
import {SelectField} from '../../inputs/SelectField';
import {RegressionSequenceGuide} from './RegressionSequence';
import {nextSequence,sequenceMethod,type AnalysisSequence,type ComparisonDesign,type WorkflowKind} from './analysisSequencesState';
import type {RegressionSequenceInputs,RegressionSequenceMethod} from './regressionSequenceState';
import type {Dataset} from '../../../types';
import './regressionSequence.css';

const labels:Record<WorkflowKind,string>={descriptive:'Descriptive workflow',comparison:'Group comparison workflow',time:'Time series workflow'};
const steps:Record<WorkflowKind,[string,string]>={descriptive:['Describe the data','Check the distribution'],comparison:['Describe the data','Compare groups'],time:['Explore seasonality','Forecast the series']};
type Reason=(method:AnalysisMethod)=>string|undefined;
export function AnalysisSequences({dataset,reason,onLaunch,onRegressionSequence,initialKind='descriptive',initialDesign='two_groups'}:{dataset:Dataset|null;reason:Reason;onLaunch:(sequence:AnalysisSequence)=>void;onRegressionSequence:(method:RegressionSequenceMethod,inputs:RegressionSequenceInputs)=>void;initialKind?:WorkflowKind|'regression';initialDesign?:ComparisonDesign}){
 const [selected,setSelected]=useState<WorkflowKind|'regression'>(initialKind);
 const [design,setDesign]=useState<ComparisonDesign>(initialDesign);
 const sequence:AnalysisSequence={kind:selected==='regression'?'descriptive':selected,step:0,design};
 return <div className="analysis-sequences"><div className="workflow-chooser" role="group" aria-label={t('Choose a step-by-step workflow')}>{(['descriptive','comparison','regression','time'] as const).map(value=><button key={value} type="button" className="button" aria-pressed={selected===value} onClick={()=>setSelected(value)}>{t(value==='regression'?'Regression workflow':labels[value])}</button>)}</div>
 {selected==='regression'?<RegressionSequenceGuide dataset={dataset} reason={reason} onLaunch={onRegressionSequence}/>:<section className="panel regression-sequence regression-sequence-guide" aria-label={t(labels[selected])}>
 <h2>{t(labels[selected])}</h2><p>{t('Review the settings and run each step yourself. You can stop after any result.')}</p>
 <ol className="regression-sequence-plan">{steps[selected].map(label=><li key={label}><strong>{t(label)}</strong></li>)}</ol>
 {selected==='descriptive'&&<p>{t('The distribution check is optional and does not establish the assumptions for every analysis.')}</p>}
 {selected==='comparison'&&<><SelectField label={t('Study design')} value={design} options={[{value:'two_groups',label:t('Two independent groups')},{value:'many_groups',label:t('Three or more independent groups')},{value:'paired',label:t('Paired observations') }]} onChange={value=>setDesign(value as ComparisonDesign)}/><p>{t('Choose the design from how observations were collected, not from the data alone.')}</p></>}
 {selected==='time'&&<p>{t('Decomposition is optional and requires a regular series with a meaningful seasonal period. You can go directly to forecasting.')}</p>}
 <div className="button-row"><ExplainedButton className="button primary" reason={reason(sequenceMethod(sequence))} onClick={()=>onLaunch(sequence)}>{t('Start the workflow')}</ExplainedButton>{selected==='time'&&<ExplainedButton className="button" reason={reason('autoregression')} onClick={()=>onLaunch({...sequence,step:1})}>{t('Go straight to forecasting')}</ExplainedButton>}</div>
 </section>}</div>;
}
export function AnalysisSequenceStep({sequence,config,hasResult,reason,onLaunch,compact=false}:{sequence:AnalysisSequence;config:AnalysisConfig;hasResult:boolean;reason:Reason;onLaunch:(sequence:AnalysisSequence)=>void;compact?:boolean}){
 const next=nextSequence(sequence,config);
 return <section className="regression-sequence regression-sequence-step" aria-label={t(labels[sequence.kind])}>
 <ol className="regression-sequence-trail" aria-label={t(labels[sequence.kind])}>{steps[sequence.kind].map((label,index)=><li key={label} aria-current={index===sequence.step?'step':undefined}>{t(label)}</li>)}</ol>
 {!compact&&sequence.kind==='comparison'&&<p>{t(sequence.design==='paired'?'Paired observations':sequence.design==='many_groups'?'Three or more independent groups':'Two independent groups')}</p>}
 {!compact&&sequence.kind==='time'&&sequence.step===0&&<p>{t('Decomposition is optional and requires a regular series with a meaningful seasonal period. You can go directly to forecasting.')}</p>}
 {hasResult&&sequence.step===0&&<div className="button-row"><ExplainedButton className="button" reason={reason(sequenceMethod(next))} onClick={()=>onLaunch(next)}>{t('Continue to the next step')}</ExplainedButton></div>}
 </section>;
}
