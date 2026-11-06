import {useEffect,useState} from 'react';
import {api} from '../../api';
import {t} from '../../i18n';
import {formatDate} from '../../preferences';
import type {SchemaChangeImpact,SourceSchemaChange as Change} from './quality';
export function SourceSchemaChange({id,change}:{id:string;change:Change}) {
 const [open,setOpen]=useState(false),[impact,setImpact]=useState<SchemaChangeImpact|null>(null),[error,setError]=useState(''),[retry,setRetry]=useState(0);
 useEffect(()=>{setImpact(null);setError('');if(!open)return;const controller=new AbortController();api<SchemaChangeImpact>(`/managed-sources/${encodeURIComponent(id)}/schema-change`,{signal:controller.signal}).then(setImpact).catch(e=>{if(!controller.signal.aborted)setError(e.message);});return()=>controller.abort();},[id,change.detected_at,open,retry]);
 return <details className="management-schema-change" onToggle={e=>setOpen(e.currentTarget.open)}><summary>{t('Schema change · refresh blocked')}</summary>
  <p className="small-note">{formatDate(change.detected_at)} · {t('The last successful version is preserved. Restore the source schema and retry, or register a new dataset.')}</p>
  {!!change.diff.added.length&&<p>{t('Added columns')}: {change.diff.added.map(c=>`${c.name} (${c.dtype})`).join(', ')}</p>}
  {!!change.diff.removed.length&&<p>{t('Removed columns')}: {change.diff.removed.map(c=>`${c.name} (${c.dtype})`).join(', ')}</p>}
  {change.diff.type_changed.map(c=><p key={c.name}><strong>{c.name}</strong>: {c.before} → {c.after}</p>)}
  {change.diff.order_changed&&<p>{t('Column order changed.')}</p>}
  <h4>{t('Dependent assets')}</h4>
  {error?<p role="alert">{error}<button type="button" className="text-button" onClick={()=>setRetry(v=>v+1)}>{t('Retry')}</button></p>:!impact?<p role="status">{t('Loading dependency information…')}</p>:<>
   <p className="small-note">{t('Only assets you can access are shown. Pinned dataset versions remain unchanged.')}</p><p className="small-note">{t('Scope: current datasets and dashboards. Retained history, trained models and relationship graphs are excluded.')}</p>
   {impact.impact.datasets.length>0&&<ul>{impact.impact.datasets.map(d=><li key={d.id}>{d.name} · {t(d.direct?'Direct dependency':'Indirect dependency')}</li>)}</ul>}
   {impact.impact.dashboards.length>0&&<ul>{impact.impact.dashboards.map(d=><li key={d.id}>{d.name} · {d.widget_count} {t('widgets')}</li>)}</ul>}
   {!impact.impact.datasets.length&&!impact.impact.dashboards.length&&<p>{t('No visible dependent assets were found.')}</p>}
  </>}
 </details>;
}
