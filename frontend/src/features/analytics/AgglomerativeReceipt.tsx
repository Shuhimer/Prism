import type {ReactNode} from 'react';
import {t} from '../../i18n';
import {number} from '../../api';
import type {AnalysisResult} from '../../types';
export const linkageLabel=(value?:string)=>({ward:'Ward',complete:'Complete linkage',average:'Average linkage',single:'Single linkage'} as Record<string,string>)[value||'']||value||'';
export const distanceLabel=(value?:string)=>({euclidean:'Euclidean',manhattan:'Manhattan',cosine:'Cosine'} as Record<string,string>)[value||'']||value||'';
export function AgglomerativeReceipt({result,context}:{result:AnalysisResult;context?:ReactNode}){
 const model=result.agglomerative_model;if(result.method!=='agglomerative_clustering'||!model)return null;
 const fitted=model.fitted_rows??result.plot?.fitted_rows,displayed=model.displayed_rows??result.plot?.displayed_rows,projection=model.projection_features??result.plot?.projection_features??[];
 const eligible=model.eligible_rows??result.automatic_selection?.eligible_rows,sampled=result.automatic_selection?.strategy==='uniform'||typeof eligible==='number'&&typeof fitted==='number'&&fitted<eligible;
 const constants=model.constant_features||[],constantCount=model.constant_feature_count??constants.length;
 return <div className="analysis-compact-receipt agglomerative-receipt" data-agglomerative-receipt="true" role="note"><div className="compact-receipt-line"><span>{sampled?`${t('Sampled result')} · `:''}{t(linkageLabel(model.linkage))} / {t(distanceLabel(model.metric))} · {t(typeof eligible==='number'?'Fitted / eligible rows':'Fitted rows')}: {typeof fitted==='number'?number(fitted):'—'}{typeof eligible==='number'?` / ${number(eligible)}`:''}</span><details className="compact-receipt-details"><summary>{t('분석 참고')}</summary>
  <p>{t('Fixed standard scaling; cluster IDs and linkage distances are not probabilities or validated classes.')}</p>
  {projection.length>0?<p>{t('Standardized feature projection')}: {projection.join(', ')}</p>:null}
  {typeof displayed==='number'&&<p>{t('Displayed points')}: {number(displayed)}</p>}
  {typeof model.displayed_merges==='number'&&<p>{t('Displayed / total merges')}: {number(model.displayed_merges)} / {number(model.merge_count)}</p>}
  {typeof (model.seed??result.automatic_selection?.seed)==='number'&&sampled&&<p>{t('Sampling seed')}: {model.seed??result.automatic_selection?.seed}</p>}
  <p>{t('Merge distance is not membership probability.')}{' '}{model.merge_distance_semantics}</p>{context}</details></div>
  {constantCount>0&&<strong>{t('Constant features · no observed separation')}: {constants.length?constants.join(', '):number(constantCount)}</strong>}
  {model.original_mean_range_status==='unrepresentable'&&<strong>{t('Some original-unit means are outside display range.')}</strong>}
 </div>;
}
export type AgglomerativeValidation={fitted_rows:number;excluded_invalid_rows?:number;feature_count:number;constant_features?:string[]};
export function AgglomerativePreflight({value}:{value?:AgglomerativeValidation}){
 if(!value)return null;
 return <div data-agglomerative-preflight="true" role="note"><p>{t('Fitted rows')}: {number(value.fitted_rows)} · {t('Features')}: {value.feature_count} · {t('Standardized')}</p>{value.constant_features?.length? <p>{t('Constant features · no observed separation')}: {value.constant_features.join(', ')}</p>:null}</div>;
}
