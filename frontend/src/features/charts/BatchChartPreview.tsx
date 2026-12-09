import {useEffect,useMemo,useRef,useState} from 'react';
import {ArrowDownToLine,Plus,Pencil} from 'lucide-react';
import {HelpTip} from '../inputs/HelpTip';
import {chartGuidance} from './chartGuidance';
import {requestChartPreview} from './previewScheduler';
import {t} from '../../i18n';
import type {ChartResultCache} from './chartResultCache';
import {chartExportActions} from './chartExport';
import {useContextMenu} from '../context-menu/ContextMenu';
import {ChartView,type ChartInstance} from './ChartViewLazy';
import {chartOption} from './localizedChartOptions';
import {chartComputation,chartInputIssues,chartQueryKey,chartResultKey,chartRenderKey} from './builderContract';
import {useLocale} from '../../i18n';
import type {ChartConfig,ChartResult,Dataset} from '../../types';

/** Fetch and mount only visible cards. Reuse recent file results within the collection cache budget. */
export function BatchChartPreview({cache,dataset,version,config,showTitle=false,onSave,onEdit,canSave}:{cache:ChartResultCache<ChartResult>;dataset:Dataset;version:string;config:ChartConfig;onSave:(config:ChartConfig[])=>void;canSave:boolean;showTitle?:boolean;onEdit?:()=>void}){
 const contextMenu=useContextMenu();
 const node=useRef<HTMLElement|null>(null),chart=useRef<ChartInstance|null>(null);
 const [visible,setVisible]=useState(false),[computed,setComputed]=useState<{key:string;cache:ChartResultCache<ChartResult>;value:ChartResult}|null>(null);
 const [error,setError]=useState(''),[retry,setRetry]=useState(0),[loading,setLoading]=useState(false);
 const language=useLocale();
 const key=chartResultKey(dataset.id,version,config),queryKey=chartQueryKey(config);
 const computation=useMemo(()=>chartComputation(config),[queryKey]);
 const renderKey=useMemo(()=>chartRenderKey(config),[config]);
 const issues=useMemo(()=>chartInputIssues(config,dataset),[queryKey,dataset]),issueKey=issues.join('\n');
 const result=computed?.cache===cache&&computed.key===key?computed.value:null;
 const reusable=dataset.kind==='file'&&!config.metric&&!config.related_filters?.length;
 useEffect(()=>{
  if(typeof IntersectionObserver==='undefined'){setVisible(true);return;}
  const observer=new IntersectionObserver(entries=>setVisible(entries.some(entry=>entry.isIntersecting)),{rootMargin:'120px'});
  if(node.current)observer.observe(node.current);
  return()=>observer.disconnect();
 },[]);
 useEffect(()=>{
  if(!visible){setComputed(null);return;}
  if(issueKey||result)return;
  const recent=reusable?cache.get(key):undefined;
  if(recent){setComputed({cache,key,value:recent});setLoading(false);setError('');return;}
  const controller=new AbortController();setComputed(null);setLoading(true);setError('');
  requestChartPreview(dataset,version,config,computation,controller.signal)
   .then(value=>{
     if(controller.signal.aborted)return;
     if(reusable)cache.set(key,value);
     setComputed({cache,key,value});
   })
   .catch(reason=>{if(!controller.signal.aborted)setError(reason.message);})
   .finally(()=>{if(!controller.signal.aborted)setLoading(false);});
  return()=>{controller.abort();};
 },[visible,key,issueKey,retry,result,computation,cache,reusable]);

 const option=useMemo(()=>visible&&result?chartOption(config,result):null,[visible,result,renderKey,language]);
 const title=(showTitle||config.auto_title)&&config.title ? config.title : `${config.x} × ${config.y}`;
 return <article ref={node} className="panel batch-chart-card" aria-label={title}>
  <div className="preview-heading"><div className="chart-preview-title"><h3 title={config.title}>{title}</h3><HelpTip label={t('How to read this chart')}>{t(chartGuidance[config.kind].read)}</HelpTip></div><div className="preview-actions">{onEdit&&<button type="button" className="icon-button" aria-label={`${t('Edit chart')} · ${title}`} title={t('Edit chart')} onClick={onEdit}><Pencil size={16}/></button>}
   <button type="button" className="icon-button" aria-haspopup="menu" title={t('Export chart')} aria-label={`${t('Export chart')} · ${title}`} disabled={!result||!visible} onClick={event=>contextMenu(event,chartExportActions(chart.current,result,title))}><ArrowDownToLine size={16}/></button>
   <button type="button" className="icon-button" title={t('대시보드로 보내기')} aria-label={`${t('대시보드로 보내기')} · ${title}`} disabled={!canSave||!!issues.length} onClick={()=>onSave([config])}><Plus size={16}/></button>
  </div></div>
  <div className="batch-chart-viewport">{issues.length?<p className="small-note" role="alert">{issues.map(t).join(' · ')}</p>:error?<div className="batch-chart-placeholder" role="alert"><p>{error}</p><button type="button" className="button" onClick={()=>{setError('');setRetry(value=>value+1);}}>{t('다시 시도')}</button></div>:option?<ChartView compact option={option} onReady={value=>{chart.current=value;}}/>:<div className="batch-chart-placeholder" role="status">{t(visible&&loading?'Loading chart…':'Charts load as you scroll.')}</div>}</div>
 </article>;
}
