import type {ReactNode} from 'react';
import {t} from '../../i18n';
import {number} from '../../api';
import type {AnalysisResult} from '../../types';
import {ScopeReceipt} from './ScopeReceipt';
import {hasModelRangeStatus,mixtureProjection} from './mixturePresentation';
export function MixtureReceipt({result,compact=false,disclosed=false,context}:{result:AnalysisResult;compact?:boolean;disclosed?:boolean;context?:ReactNode}){
 const projection=mixtureProjection(result),model=result.mixture_model;
 if(!projection)return null;
 const outOfRange=model?.original_unit_range_warning===true||[model?.means_status,model?.covariance_status,model?.scaler?.center_status,model?.scaler?.scale_status].some(hasModelRangeStatus);
 const precisionLimited=(model?.raw_mean_precision_limited_count||0)>0;
 const constants=model?.constant_features??model?.scaler?.constant_features,constantCount=model?.constant_feature_count??constants?.length??0;
 if(compact){
  const eligible=result.automatic_selection?.eligible_rows,sampled=typeof eligible==='number'&&projection.fitted!=null&&projection.fitted<eligible;
  return <div className="analysis-compact-receipt" role="note" data-mixture-receipt="true"><div className="compact-receipt-line"><span>{sampled?`${t('Sampled result')} · `:''}{projection.converged===true?t('Converged'):''}{projection.fitted!=null?` · ${t(typeof eligible==='number'?'Fitted / eligible rows':'Fitted rows')}: ${number(projection.fitted)}${typeof eligible==='number'?` / ${number(eligible)}`:''}`:''}{projection.displayed!=null?` · ${t('Displayed points')}: ${number(projection.displayed)}`:''}</span><details className="compact-receipt-details"><summary>{t('분석 참고')}</summary><MixtureReceipt result={result} disclosed/><ScopeReceipt value={result.automatic_selection}/>{context}</details></div>
   {projection.converged===false&&<strong>{t('Not converged · exploratory fit')}</strong>}
   {constantCount>0?<strong>{t('Constant features · no observed separation')}: {constants?.length?constants.join(', '):number(constantCount)}</strong>:null}
   {precisionLimited&&<strong>{t('Some fitted original-unit means are unavailable at the recorded numeric precision.')}</strong>}{outOfRange&&<strong>{t('Some original-unit summaries exceed numeric range; see status columns.')}</strong>}
  </div>;
 }
 return <div className="mixture-receipt fisher-inference" role="note" data-mixture-receipt={disclosed?undefined:"true"}>
  {projection.converged===false?<strong>{t('Not converged · exploratory fit')}</strong>:projection.converged===true&&<span>{t('Converged')}{model?.n_iter!=null?` · ${number(model.n_iter)} ${t('Iterations')}`:''}</span>}
  {projection.fitted!=null&&<span>{t('Fitted rows')}: {number(projection.fitted)}</span>}{projection.displayed!=null&&<span>{t('Displayed points')}: {number(projection.displayed)}</span>}
  {projection.features.length>0&&<span>{t(projection.features.length===1?'One-feature standardized strip':'Standardized feature projection')}: {projection.features.join(', ')}</span>}
  {constantCount>0? <strong>{t('Constant features · no observed separation')}: {constants?.length?constants.join(', '):number(constantCount)}</strong>:null}
  {precisionLimited&&<strong>{t('Some fitted original-unit means are unavailable at the recorded numeric precision.')}</strong>}{outOfRange&&<strong>{t('Some original-unit summaries exceed numeric range; see status columns.')}</strong>}
 </div>;
}
