import type {AnalysisConfig,AnalysisMethod,AnalysisResult,Dataset} from '../../types';
import {t} from '../../i18n';
import {methods} from '../../catalog';
import {analysisFollowUps} from './analysisFollowUps';

export function AnalysisFollowUps({result,dataset,availableMethods,guided,busy,onSelect,onChooseAnother,reason,featureLimit}:{
 result:AnalysisResult;dataset:Dataset|null;availableMethods:readonly AnalysisMethod[];guided:boolean;busy:boolean;
 featureLimit:(method:AnalysisMethod)=>number;
 onSelect:(config:AnalysisConfig)=>void;onChooseAnother:()=>void;reason:(method:AnalysisMethod)=>string|undefined;
}){
 const options=analysisFollowUps(result,dataset,availableMethods.filter(method=>!reason(method)),guided,featureLimit);
 if(!options.length)return null;
 return <section className="analysis-follow-ups" aria-label={t('Suggested next analyses')}>
  <h3>{t('Suggested next analyses')}</h3>
  <div className="analysis-follow-up-list">{options.map(option=>{
   const method=option.method;
   const unavailable=method?reason(method):undefined;
   const label=method?methods.find(item=>item.method===method)?.label||method:undefined;
   return <article className="analysis-follow-up" key={option.id}>
    <div><strong>{t(option.title)}</strong>{label&&<span className="analysis-follow-up-method">{t(label)}</span>}<p>{t(option.reason)}</p></div>
    {method&&option.config?<button type="button" className="button" disabled={busy||!!unavailable} title={unavailable? t(unavailable):undefined} onClick={()=>onSelect(option.config!)}>{t('Set up follow-up analysis')}</button>
     :<button type="button" className="button" disabled={busy} onClick={onChooseAnother}>{t('Choose an analysis method')}</button>}
   </article>;
  })}</div>
 </section>;
}
