import {useId,useState} from 'react';
import {ChevronDown} from 'lucide-react';
import {t} from '../../i18n';
import type {ChartRecommendation} from './chartRecommendations';
import {chartGuidance} from './chartGuidance';
import {recommendationHasChanges,recommendationRoles,visibleRecommendationRoles} from './recommendationRoles';
import type {ChartConfig} from '../../types';

const aggregationLabels:Record<string,string>={sum:'Sum',mean:'Mean',count:'Count',median:'Median',min:'Minimum',max:'Maximum'};

export function ColumnRecommendations({recommendation,onApply,sharedY}:{recommendation:ChartRecommendation;sharedY:boolean;onApply:(config:ChartConfig)=>void}) {
 const {config,suggested,missingRoles,confidence}=recommendation;
 const [expanded,setExpanded]=useState(false),id=useId();
 const roles=recommendationRoles(config,chartGuidance[config.kind]).filter(role=>!sharedY||role.key!=='y');
 return <div className="chart-column-recommendations">
  <div className="chart-recommendation-actions">
   <button type="button" className="text-button" aria-expanded={expanded} aria-controls={id} onClick={()=>setExpanded(!expanded)}>{t('Recommended columns')}<ChevronDown size={13} aria-hidden="true"/></button>
   {recommendationHasChanges(suggested,roles)&&<button type="button" className="text-button" disabled={confidence==='unavailable'} onClick={()=>onApply(config)}>{t('Auto configure')}</button>}
  </div>
  <div id={id} className="chart-mapping-body" hidden={!expanded}>
   <dl>{visibleRecommendationRoles(config,roles).map(({key,label})=>{
    const value=config[key];
    const display=Array.isArray(value)?value.join(', ')||'—':key==='aggregation'?t(aggregationLabels[String(value)]||String(value||'—')):String(value||'—');
    return <div key={key}><dt>{t(label)}</dt><dd>{display}</dd></div>;
   })}</dl>
   <p className="small-note">{t('Suggestions use cached column types, coverage and variation. Confirm domain roles and joint values before use.')}</p>
  </div>
  {!!missingRoles.length&&<p className="small-note" role="status">{t('Review required roles')}: {missingRoles.map(role=>t(roles.find(item=>item.key===role)?.label||role)).join(', ')}</p>}
 </div>;
}
