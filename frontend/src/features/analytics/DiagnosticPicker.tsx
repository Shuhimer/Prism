import {SelectField} from '../../components';
import {t} from '../../i18n';
import type {AnalysisResult} from '../../types';
import {diagnosticKeys,diagnosticNames} from './diagnosticSelection';
export function DiagnosticPicker({result,value,change}:{result:AnalysisResult;value:string;change:(key:string)=>void}){
 const keys=diagnosticKeys.filter(key=>result.diagnostics?.[key]);if(!keys.length&&!value)return null;
 return <div className="diagnostic-picker" data-diagnostic-picker="true"><SelectField label={t('Diagnostic view')} value={value} options={[{value:'',label:t('Original result')},...(value&&!keys.includes(value as typeof keys[number])?[{value,label:`${t(diagnosticNames[value as keyof typeof diagnosticNames]||'Unknown diagnostic selection.')} · ${t('Unavailable')}`}]:[]),...keys.map(key=>({value:key,label:`${t(diagnosticNames[key])}${result.diagnostics?.[key]?.status!=='available'?` · ${t('Unavailable')}`:''}`}))]} onChange={change}/><p className="small-note">{t('Views use the same stored evaluation. Switching does not refit the model or change its holdout.')}</p></div>;
}
