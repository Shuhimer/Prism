import {useId,useState} from 'react';
import {createPortal} from 'react-dom';
import {Info,X} from 'lucide-react';
import {t} from '../../i18n';
import {formatDate} from '../../preferences';
import {useDialogFocus} from '../../useDialogFocus';
import type {ChartResult} from '../../types';
import {metricExpression} from './model';
import './metricInformation.css';
type Metric=NonNullable<ChartResult['metric']>;
function InformationDialog({metric,title,close}:{metric:Metric;title:string;close:()=>void}){
 const heading=useId(),focus=useDialogFocus(close);
 const expression=metric.measure&&metric.aggregation?metricExpression({...metric,measure:metric.measure,aggregation:metric.aggregation}):null;
 return createPortal(<div className="modal-backdrop metric-information-backdrop" data-export-ignore="true" onPointerDown={e=>e.stopPropagation()} onClick={e=>{e.stopPropagation();if(e.target===e.currentTarget)close();}} onWheel={e=>e.stopPropagation()}>
  <section ref={focus} tabIndex={-1} role="dialog" aria-modal="true" aria-labelledby={heading} className="metric-information-dialog panel">
   <header><div><h2 id={heading}>{t('Metric provenance')}</h2><p>{title}</p></div><button type="button" className="icon-button" aria-label={t('닫기')} onClick={close}><X size={18} aria-hidden="true"/></button></header>
   <div className="metric-information-body"><dl><dt>{t('Metric name')}</dt><dd>{metric.name} · v{metric.version}</dd><dt>{t('Unit')}</dt><dd>{metric.unit||'—'}</dd><dt>{t('Definition saved')}</dt><dd>{metric.created_at?formatDate(metric.created_at):'—'}</dd><dt>{t('Fixed source version')}</dt><dd><code>{metric.physical_version_id||'—'}</code></dd></dl><p className="small-note">{t('Definition saved time is not the source data freshness time.')}</p>{(expression||metric.scope_note)&&<div className="metric-calculation-scope"><h3>{t('Calculation basis')}</h3>{expression&&<code>{expression}</code>}{metric.scope_note&&<p>{metric.scope_note.split(/(?<=\.)\s+/).map(part=>t(part)).join(' ')}</p>}</div>}</div>
  </section>
 </div>,document.body);
}
export function MetricInformation({metric,title}:{metric:Metric;title:string}){
 const [open,setOpen]=useState(false);
 return <><button type="button" className="icon-button metric-information-trigger" aria-label={`${title} · ${t('Metric provenance')}`} title={t('Metric provenance')} aria-haspopup="dialog" aria-expanded={open} onClick={()=>setOpen(true)}><Info size={15} aria-hidden="true"/></button>{open&&<InformationDialog metric={metric} title={title} close={()=>setOpen(false)}/>}</>;
}
