import {useEffect,useRef,useState} from 'react';
import {BookMarked,ChevronDown,RefreshCw,Unlink} from 'lucide-react';
import {api,post} from '../../api';
import {SelectField} from '../../components';
import {MetricEditor} from './MetricEditor';
import {t} from '../../i18n';
import {formatDate} from '../../preferences';
import type {ChartConfig,Dataset} from '../../types';
import {detachMetric,editableMetricDefinition,metricExpression,metricChartKinds,metricDraft,useMetricVersion,type MetricDefinition,type MetricImpact,type MetricVersion} from './model';
import './metrics.css';
type Props={retryRevision?:number;dataset:Dataset|null;config:ChartConfig;setConfig:(value:ChartConfig)=>void;onPinnedDefinition?:(value:MetricVersion|null)=>void;onPinnedError?:(message:string)=>void};
export function MetricPicker({dataset,config,setConfig,onPinnedDefinition,onPinnedError,retryRevision=0}:Props){
 const [open,setOpen]=useState(false),[items,setItems]=useState<MetricVersion[]>([]),[selected,setSelected]=useState(''),[version,setVersion]=useState(''),[detail,setDetail]=useState<MetricVersion|null>(null),[error,setError]=useState(''),[notice,setNotice]=useState(''),[busy,setBusy]=useState(false),[refresh,setRefresh]=useState(0),[editor,setEditor]=useState<'new'|'revision'|null>(null),[draft,setDraft]=useState<MetricDefinition|null>(null),[impact,setImpact]=useState<MetricImpact|null>(null);
 const pinnedDefinition=useRef<MetricVersion|null>(null);
 const pending=useRef<object|null>(null);
 const [snapshotConfirmed,setSnapshotConfirmed]=useState(false);
 const [offset,setOffset]=useState(0),[nextOffset,setNextOffset]=useState<number|null>(null),[listing,setListing]=useState(false);
 function reload(){setOffset(0);setRefresh(n=>n+1);}
 const generation=useRef(0),current=useRef({datasetId:dataset?.id,config,selected});current.current={datasetId:dataset?.id,config,selected};
 useEffect(()=>()=>{generation.current++;},[]);
 useEffect(()=>{generation.current++;pending.current=null;setItems([]);setOffset(0);setNextOffset(null);setDetail(null);setImpact(null);setError('');setNotice('');setEditor(null);setSelected(config.metric?.id||'');setVersion(config.metric?String(config.metric.version):'');setOpen(!!config.metric);setBusy(false);onPinnedDefinition?.(null);onPinnedError?.('');},[dataset?.id]);
 useEffect(()=>{if(config.metric){setSelected(config.metric.id);setVersion(String(config.metric.version));}},[config.metric?.id,config.metric?.version]);
 useEffect(()=>{if(!dataset||(!open&&!config.metric))return;const controller=new AbortController();setError('');setListing(true);api<{metrics:MetricVersion[];has_more?:boolean;next_offset?:number|null}>(`/metrics?dataset_id=${encodeURIComponent(dataset.id)}&offset=${offset}&limit=200`,{signal:controller.signal}).then(value=>{if(controller.signal.aborted)return;setItems(previous=>offset===0?value.metrics:[...new Map([...previous,...value.metrics].map(item=>[item.id,item])).values()]);setNextOffset(value.has_more&&typeof value.next_offset==='number'?value.next_offset:null);}).catch(e=>{if(!controller.signal.aborted){setItems([]);setError(e.message);}}).finally(()=>{if(!controller.signal.aborted)setListing(false);});return()=>controller.abort();},[dataset?.id,open,refresh,offset,!!config.metric]);
 useEffect(()=>{setDetail(null);setImpact(null);setError('');if(!selected||!Number.isInteger(Number(version))||Number(version)<1)return;const controller=new AbortController();api<MetricVersion>(`/metrics/${encodeURIComponent(selected)}/versions/${version}`,{signal:controller.signal}).then(value=>{if(controller.signal.aborted)return;setDetail(value);if(value.dataset_id!==dataset?.id)setError(t('This metric belongs to another dataset. Detach it or switch to its source.'));}).catch(e=>{if(!controller.signal.aborted){setError(e.message);const reference=current.current.config.metric;if(reference?.id===selected&&reference.version===Number(version))onPinnedError?.(e.message);}});return()=>controller.abort();},[selected,version,dataset?.id,refresh,retryRevision]);
 useEffect(()=>{if(!config.metric){pinnedDefinition.current=null;onPinnedDefinition?.(null);onPinnedError?.('');return;}if(detail?.id===config.metric.id&&detail.version===config.metric.version){pinnedDefinition.current=detail;onPinnedDefinition?.(detail);onPinnedError?.(detail.dataset_id===dataset?.id?'':t('This metric belongs to another dataset. Detach it or switch to its source.'));}},[detail,config.metric?.id,config.metric?.version,onPinnedDefinition,onPinnedError,dataset?.id]);
 const selectedItem=items.find(item=>item.id===selected),latest=selectedItem?.latest_version||detail?.latest_version||1;
 const supported=metricChartKinds.has(config.kind)&&!config.measures?.length;
 function choose(id:string){setSelected(id);setVersion(String(items.find(item=>item.id===id)?.version||1));setError('');setEditor(null);setNotice('');}
 function edit(mode:'new'|'revision'){if(!dataset)return;setError('');setNotice('');setEditor(mode);setSnapshotConfirmed(false);setDraft({...(mode==='revision'&&detail?editableMetricDefinition(detail):metricDraft(dataset.id,config)),physical_version_id:dataset.managed_source?.current_version_id||dataset.id});}
 async function save(){
  if(!draft||!dataset||busy||pending.current||!snapshotConfirmed)return;
  const stamp=generation.current,token={},definition={...draft};pending.current=token;
  setBusy(true);setError('');setNotice('');
  try{
   const value=await api<MetricVersion>(editor==='revision'?`/metrics/${encodeURIComponent(selected)}/versions`:'/metrics',post({...definition,...(editor==='revision'?{expected_version:latest}:{})}));
   if(stamp!==generation.current)return;
   reload();setSelected(value.id);setVersion(String(value.version));setDetail(value);setEditor(null);setNotice(t('Metric saved. Choose Use this version to apply it to this chart.'));
  }catch(e){if(stamp===generation.current)setError(e instanceof Error?e.message:String(e));}
  finally{if(pending.current===token){pending.current=null;if(stamp===generation.current)setBusy(false);}}
 }
 async function showImpact(){
  if(pending.current)return;
  const stamp=generation.current,id=selected,token={};pending.current=token;setBusy(true);setError('');
  try{const value=await api<MetricImpact>(`/metrics/${encodeURIComponent(id)}/impact`);if(stamp===generation.current&&id===current.current.selected)setImpact(value);}
  catch(e){if(stamp===generation.current)setError(e instanceof Error?e.message:String(e));}
  finally{if(pending.current===token){pending.current=null;if(stamp===generation.current)setBusy(false);}}
 }

 function detach(){const definition=pinnedDefinition.current;const known=definition?.id===config.metric?.id&&definition?.version===config.metric?.version;const next=detachMetric(config,definition);if((next.cross_filters?.length||0)>100){setError(t('The combined filters exceed 100. Reduce the extra chart filters before detaching.'));return;}setConfig(next);setNotice(t(known?'Metric detached. The chart now uses its own settings and the current dataset.':'Metric detached. Unavailable base filters could not be restored; review the chart filters.'));}
 function apply(){if(!detail||!supported||detail.id!==selected||detail.version!==Number(version)||detail.dataset_id!==current.current.datasetId)return;setConfig(useMetricVersion(current.current.config,detail));setNotice(t('Metric version pinned. Existing charts are not updated automatically.'));}
 return <details className="metric-picker" open={open} onToggle={event=>setOpen(event.currentTarget.open)}><summary><BookMarked size={14} aria-hidden="true"/>{t('Reusable metrics')}{config.metric&&<span> · {t('Snapshot')} v{config.metric.version}</span>}<ChevronDown size={14} className="metric-disclosure" aria-hidden="true"/></summary>{open&&<div className="metric-picker-body">
  {!dataset?<p className="small-note">{t('Select a dataset first.')}</p>:<>
   <div className="metric-picker-toolbar"><span className="small-note">{t('Definitions pin a data version, aggregation and base filters.')}</span><button type="button" className="icon-button" aria-label={t('Refresh metrics')} title={t('Refresh metrics')} disabled={busy||listing} onClick={reload}><RefreshCw size={14}/></button></div>
   <SelectField searchable label={t('Saved metric')} value={selected} disabled={busy} options={items.map(item=>({value:item.id,label:`${item.name} · v${item.latest_version}`}))} onChange={choose} empty={t('Select a metric')}/>
   {nextOffset!==null&&<><p className="small-note">{t('Search covers loaded metrics. Load more to include additional definitions.')}</p><button type="button" className="text-button" disabled={busy||listing} onClick={()=>setOffset(nextOffset)}>{t('Load more metrics')}</button></>}
   {selected&&<label className="field"><span>{t('Metric version')}</span><input type="number" min="1" max={latest} step="1" value={version} disabled={busy} onChange={e=>{setVersion(e.target.value);setError('');setEditor(null);}}/><small>{t('Latest version')}: {latest}</small></label>}
   {detail&&<section className="metric-definition"><strong>{detail.name} · v{detail.version}</strong>{detail.description&&<p>{detail.description}</p>}{detail.dataset_id!==dataset.id&&<p role="alert">{t('Metric source dataset')}: {detail.dataset_id}</p>}<p>{metricExpression(detail)}{detail.unit&&` · ${detail.unit}`}</p><p className="small-note">{t('Pinned data version')}: {detail.physical_version_id}</p><p className="small-note">{formatDate(detail.created_at)} · {detail.created_by}</p>
    {detail.grain_columns.length>0&&<p>{t('Row grain keys')}: {detail.grain_columns.join(', ')}</p>}
    {(detail.filter_column||detail.filters.length>0)&&<details><summary>{t('Metric base filters')}</summary>{detail.filter_column&&<p>{detail.filter_column} {detail.filter_op} {detail.filter_value}</p>}{detail.filters.map((filter,i)=><p key={i}>{filter.column}: {filter.operator==='in'?(filter.values||[]).join(', '):`${filter.lower??'…'} – ${filter.upper??'…'}`}</p>)}</details>}
    <div className="button-row"><button type="button" className="button" disabled={busy||!supported||detail.dataset_id!==dataset.id} onClick={apply}>{t('Use this version')}</button><button type="button" className="text-button" disabled={busy} onClick={()=>void showImpact()}>{t('Where used')}</button>{detail.can_edit&&<button type="button" className="text-button" disabled={busy} onClick={()=>edit('revision')}>{t('Create next version')}</button>}</div>
   </section>}
   {config.metric&&(!pinnedDefinition.current||pinnedDefinition.current.id!==config.metric.id||pinnedDefinition.current.version!==config.metric.version)&&<p className="small-note">{t('The applied metric definition is unavailable. Detaching cannot restore its base filters; review the chart settings.')}</p>}
   {config.metric&&<button type="button" className="text-button" disabled={busy} onClick={detach}><Unlink size={13}/>{t('Detach metric')}</button>}
   {impact&&<div className="metric-impact"><p>{t('Existing references keep their pinned version.')}</p><ul>{impact.assets.map(asset=><li key={`${asset.board_id}:${asset.widget_id}`}>{asset.name} · v{asset.metric_version}</li>)}</ul>{!impact.assets.length&&<p>{t('No visible chart references.')}</p>}</div>}
   {!supported&&<p className="small-note">{t('Metrics require a supported single-measure aggregate chart. Detach the metric to use other chart types.')}</p>}
   {!editor&&<button type="button" className="text-button" disabled={busy||!supported} onClick={()=>edit('new')}>{t('Save current measure as a metric')}</button>}
   {editor&&draft&&<MetricEditor key={editor} dataset={dataset} draft={draft} change={setDraft} busy={busy} confirmed={snapshotConfirmed} confirm={setSnapshotConfirmed} revision={editor==='revision'} save={()=>void save()} cancel={()=>setEditor(null)}/>}
  </>}{error&&<p className="small-note" role="alert">{error}</p>}{notice&&<p className="small-note" role="status">{notice}</p>}
 </div>}</details>;
}
