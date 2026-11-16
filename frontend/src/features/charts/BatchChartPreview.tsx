import {useEffect,useMemo,useRef,useState} from 'react';
import {ArrowDownToLine,Plus,Pencil} from 'lucide-react';
import {api,post} from '../../api';
import {t} from '../../i18n';
import {ChartView,exportImage,type ChartInstance} from './ChartView';
import {chartOption} from './localizedChartOptions';
import {chartComputation,chartInputIssues,chartQueryKey,chartResultKey,chartRenderKey} from './builderContract';
import {useLocale} from '../../i18n';
import type {ChartConfig,ChartResult,Dataset} from '../../types';

/** Fetch and mount only visible cards. Keep completed data when scrolling back. */
export function BatchChartPreview({dataset,version,config,showTitle=false,onSave,onEdit,canSave}:{dataset:Dataset;version:string;config:ChartConfig;onSave:(config:ChartConfig[])=>void;canSave:boolean;showTitle?:boolean;onEdit?:()=>void}){
 const node=useRef<HTMLElement|null>(null),chart=useRef<ChartInstance|null>(null);
 const [visible,setVisible]=useState(false),[computed,setComputed]=useState<{key:string;value:ChartResult}|null>(null);
 const [error,setError]=useState(''),[retry,setRetry]=useState(0),[loading,setLoading]=useState(false);
 const language=useLocale();
 const key=chartResultKey(dataset.id,version,config),queryKey=chartQueryKey(config);
 const computation=useMemo(()=>chartComputation(config),[queryKey]);
 const renderKey=useMemo(()=>chartRenderKey(config),[config]);
 const issues=useMemo(()=>chartInputIssues(config,dataset),[queryKey,dataset]),issueKey=issues.join('\n');
 const result=computed?.key===key?computed.value:null;
 useEffect(()=>{
  if(typeof IntersectionObserver==='undefined'){setVisible(true);return;}
  const observer=new IntersectionObserver(entries=>setVisible(entries.some(entry=>entry.isIntersecting)),{rootMargin:'120px'});
  if(node.current)observer.observe(node.current);
  return()=>observer.disconnect();
 },[]);
 useEffect(()=>{
  if(!visible||issueKey||result)return;
  const controller=new AbortController();setLoading(true);setError('');
  const timer=setTimeout(()=>{api<ChartResult>(`/datasets/${encodeURIComponent(dataset.id)}/chart`,{...post(computation),signal:controller.signal})
   .then(value=>{if(!controller.signal.aborted)setComputed({key,value});})
   .catch(reason=>{if(!controller.signal.aborted)setError(reason.message);})
   .finally(()=>{if(!controller.signal.aborted)setLoading(false);});},250);
  return()=>{controller.abort();clearTimeout(timer);};
 },[visible,key,issueKey,retry,result,computation]);
 useEffect(()=>{if(!visible&&computed&&(computed.key!==key||computed.value.data.length>10000))setComputed(null);},[visible,computed,key]);
 const option=useMemo(()=>visible&&result?chartOption(config,result):null,[visible,result,renderKey,language]);
 return <article ref={node} className="panel batch-chart-card" aria-label={config.title}>
  <div className="preview-heading"><h3 title={config.title}>{showTitle?config.title||config.kind:`${config.x} × ${config.y}`}</h3><div className="preview-actions">{onEdit&&<button type="button" className="icon-button" aria-label={`${t('Edit chart')} · ${config.title||`${config.x} × ${config.y}`}`} title={t('Edit chart')} onClick={onEdit}><Pencil size={16}/></button>}
   <button type="button" className="icon-button" title={t('PNG 이미지')} aria-label={`${t('PNG 이미지')} · ${config.x} × ${config.y}`} disabled={!result||!visible} onClick={()=>exportImage(chart.current,config.title,'png')}><ArrowDownToLine size={16}/></button>
   <button type="button" className="icon-button" title={t('대시보드로 보내기')} aria-label={`${t('대시보드로 보내기')} · ${config.x} × ${config.y}`} disabled={!canSave||!!issues.length} onClick={()=>onSave([config])}><Plus size={16}/></button>
  </div></div>
  <div className="batch-chart-viewport">{issues.length?<p className="small-note" role="alert">{issues.map(t).join(' · ')}</p>:error?<div className="batch-chart-placeholder" role="alert"><p>{error}</p><button type="button" className="button" onClick={()=>{setError('');setRetry(value=>value+1);}}>{t('다시 시도')}</button></div>:option?<ChartView compact option={option} onReady={value=>{chart.current=value;}}/>:<div className="batch-chart-placeholder" role="status">{t(visible&&loading?'Loading chart…':'Charts load as you scroll.')}</div>}</div>
 </article>;
}
