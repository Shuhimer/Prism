import {Info} from 'lucide-react';
import {t,tx} from '../../i18n';
import {analysisGuide} from '../../analysisGuide';
import type {AnalysisMethod} from '../../types';
export type FeaturePolicy={mode:string;minimum:number;maximum:number|null;description:string};
export function featurePolicyLabel(policy:FeaturePolicy){
  switch(policy.mode){
    case 'descriptive':return t('Type-aware summaries · all columns allowed');
    case 'independent':return tx('Analyze each column separately · up to {0} columns',[policy.maximum]);
    case 'paired':return t('Select exactly two matched columns');
    case 'ordered':return t('One measured column · order columns selected separately');
    case 'ordered_joint':return tx('Joint measured columns: {0}–{1} · order columns selected separately',[policy.minimum,policy.maximum]);
    case 'survival':return t('Duration and event columns · no predictors required');
    default:return tx('Joint analysis · select {0}–{1} columns',[policy.minimum,policy.maximum]);
  }
}
export function MethodGuidance({method,description,policy}:{method:AnalysisMethod;description:string;policy?:FeaturePolicy}){
  const guide=analysisGuide[method];
  return <div className="analysis-method-guidance">
    {policy&&<p className="analysis-input-rule"><Info size={14} aria-hidden="true"/>{featurePolicyLabel(policy)}</p>}
    {(guide||policy)&&<details key={method} className="method-help"><summary>{t('Method background and references')}</summary>
      <p className="small-note">{description}</p>
      {policy&&<p className="small-note">{t(policy.description)}</p>}
      {guide&&<div className="tip"><Info size={15}/><p>{guide.text} <a href={guide.url} target="_blank" rel="noopener noreferrer">{t('공식 이론·방법 문서')}</a></p></div>}
    </details>}
  </div>;
}
