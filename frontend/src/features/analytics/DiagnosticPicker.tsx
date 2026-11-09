import {SelectField} from '../../components';
import {t} from '../../i18n';
import type {AnalysisResult} from '../../types';
import {diagnosticKeys,diagnosticNames} from './diagnosticSelection';
export function DiagnosticPicker({result,value,change}:{result:AnalysisResult;value:string;change:(key:string)=>void}){
 const keys=diagnosticKeys.filter(key=>result.diagnostics?.[key]);if(!keys.length&&!value)return null;
 const unavailable=!!value&&!keys.includes(value as typeof keys[number]),selected=unavailable?'__unavailable_diagnostic__':value||'__original_result__';
 return <div className="diagnostic-picker" data-diagnostic-picker="true"><SelectField label={t('Diagnostic view')} value={selected} options={[{value:'__original_result__',label:t('Original result')},...(value&&!keys.includes(value as typeof keys[number])?[{value:'__unavailable_diagnostic__',label:`${t(diagnosticNames[value as keyof typeof diagnosticNames]||'Unknown diagnostic selection.')} · ${t('Unavailable')}`}]:[]),...keys.map(key=>({value:key,label:`${t(diagnosticNames[key])}${result.diagnostics?.[key]?.status!=='available'?` · ${t('Unavailable')}`:''}`}))]} onChange={next=>change(next==='__original_result__'?'':next==='__unavailable_diagnostic__'?value:next)}/><p className="small-note">{t('Views use the same stored evaluation. Switching does not refit the model or change its holdout.')}</p></div>;
}
