import {ArrowRight, Compass} from 'lucide-react';
import {t} from '../../../i18n';
import type {AnalysisMethod} from '../../../types';
import {ExplainedButton} from '../../inputs/ExplainedButton';
import type {AnalysisCategory} from '../../navigation/WorkspaceNavigation';
import type {GuideAnswers} from './guideGraph';
import {categoryPurposes} from './purposeEntry';

export function AnalysisPurposeEntry({category,onGuide,onMethod,reason}:{
  category:AnalysisCategory; onGuide:(answers:GuideAnswers)=>void; onMethod:(method:AnalysisMethod)=>void;
  reason:(method:AnalysisMethod)=>string|undefined;
}){
  const purposes=categoryPurposes[category.id]?.filter(purpose=>!purpose.method||category.methods.includes(purpose.method));
  if(!purposes?.length)return null;
  return <nav className="analysis-purpose-entry" aria-label={t('What would you like to learn?')}>
    <strong><Compass size={16} aria-hidden="true"/>{t('What would you like to learn?')}</strong>
    {purposes.map(purpose=><ExplainedButton key={purpose.label} type="button" className="analysis-purpose-action"
      data-purpose-id={purpose.method||Object.values(purpose.answers).at(-1)}
      reason={purpose.method?reason(purpose.method):undefined}
      onClick={()=>purpose.method?onMethod(purpose.method):onGuide(purpose.answers)}>
      {t(purpose.label)}<ArrowRight size={13} aria-hidden="true"/>
    </ExplainedButton>)}
  </nav>;
}
