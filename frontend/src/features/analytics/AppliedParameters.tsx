import {t} from '../../i18n';
import type {AnalysisResult} from '../../types';
export function AppliedParameters({value,centering}:{value?:AnalysisResult['applied_parameters'];centering?:NonNullable<AnalysisResult['ols']>['interaction_centering']}){
 if(!value)return null;
 return <details className="applied-model-parameters"><summary>{t('Applied model settings')} · {value.estimator}</summary><dl>{Object.entries({...value.parameters,...(value.execution?{execution:value.execution,passes:value.passes??1}:{})}).map(([key,value])=><div key={key}><dt>{key}</dt><dd>{value===null?t('Not set'):typeof value==='boolean'?t(value?'Enabled':'Disabled'):String(value)}</dd></div>)}</dl>
   {centering?.method==='training_mean'&&<><h4>{t('Predictor means used for centering')}</h4><dl>{Object.entries(centering.means).map(([name,mean])=><div key={name}><dt>{name}</dt><dd>{mean}</dd></div>)}</dl></>}
 </details>;
}
