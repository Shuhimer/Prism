import {t} from '../../i18n';
import type {AnalysisResult} from '../../types';
import {diagnosticKeys,diagnosticNames} from './diagnosticSelection';
import './diagnosticPicker.css';

/** Recorded views switch immediately; unavailable views remain inspectable. */
export function DiagnosticPicker({result,value,change}:{result:AnalysisResult;value:string;change:(key:string)=>void}){
 const keys=diagnosticKeys.filter(key=>result.diagnostics?.[key]);
 if(!keys.length&&!value)return null;
 const stale=!!value&&!keys.includes(value as typeof keys[number]);
 return <div className="diagnostic-picker" data-diagnostic-picker="true">
  <div className="diagnostic-view-options" role="group" aria-label={t('Diagnostic view')}>
   <button type="button" data-diagnostic-key="" aria-pressed={!value} onClick={()=>change('')}>{t('Original result')}</button>
   {stale&&<button type="button" data-diagnostic-key={value} aria-pressed="true" onClick={()=>change(value)}>{t(diagnosticNames[value as keyof typeof diagnosticNames]||'Unknown diagnostic selection.')} · {t('Unavailable')}</button>}
   {keys.map(key=>{
    const component=result.diagnostics?.[key],unavailable=component?.status!=='available';
    return <button type="button" key={key} data-diagnostic-key={key} aria-pressed={value===key} title={unavailable?t(component?.reason||'Unavailable'):undefined} onClick={()=>change(key)}>{t(diagnosticNames[key])}{unavailable&&<> · {t('Unavailable')}</>}</button>;
   })}
  </div>
  <p className="small-note">{t('Views use the same stored evaluation. Switching does not refit the model or change its holdout.')}</p>
 </div>;
}
