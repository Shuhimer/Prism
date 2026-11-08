import {t} from '../../i18n';
import {number} from '../../api';
import type {AnalysisResult} from '../../types';
import {fisherCohort,fisherEvidence,inferenceValue} from './fisherPresentation';
/** Result content shared by the workbench and saved/public widgets, including plot views. */
export function FisherInference({result,compact=false,estimate=false}:{result:AnalysisResult;compact?:boolean;estimate?:boolean}){
 if(result.method!=='fisher_exact')return null;
 const row=fisherEvidence(result),display=(value:unknown,status:unknown)=>inferenceValue(value,status,number,t);
 const confidence=row.confidence_level??result.parameters?.confidence_level;
 const level=typeof confidence==='number'&&Number.isFinite(confidence)?confidence*100:null,cohort=fisherCohort(result);
 const pLimited=typeof row.p_status==='string'&&(row.p_status==='underflow'||row.p_status.startsWith('unavailable_'));
 const interval=row.ci_lower_status===row.ci_upper_status&&String(row.ci_lower_status).startsWith('unavailable_')?display(null,row.ci_lower_status):`[${display(row.ci_lower,row.ci_lower_status)}, ${display(row.ci_upper,row.ci_upper_status)}]`;
 const direction=String(row.odds_direction||result.inference?.odds_direction||'');
 return <div className="fisher-inference" role="note" data-inference-status="true">
  {estimate&&<span title={direction}>{t('Conditional odds ratio')}: {display(row.conditional_odds_ratio,row.odds_ratio_status)}</span>}
  <span title={direction}>{level!=null?`${Number(level.toFixed(3))}% `:''}{t('Conditional interval')}: {interval}</span>
  {pLimited&&<strong>{t('Fisher p')}: {display(row.p_value,row.p_status)}</strong>}
  {!compact&&direction&&<span>{direction}</span>}
  {compact&&cohort&&<span>{t('Selected / eligible rows')}: {number(cohort.selected)} / {number(cohort.eligible)}</span>}
 </div>;
}
