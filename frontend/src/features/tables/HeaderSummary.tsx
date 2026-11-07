import {useEffect,useRef,useState} from 'react';
import {RotateCcw} from 'lucide-react';
import {DistributionPool,type DistributionEntry} from '../datasets/distributionPool';
import {t,tr} from '../../i18n';
import type {HeaderSummary,HeaderSummaryLoader} from './headerSummary';
import type {TableView} from './tableView';
import './headerSummary.css';
/** No dataset/API dependency: the host supplies the authorized aggregate loader. */
export function useHeaderSummary(enabled:boolean,columns:string[],view:TableView,load:HeaderSummaryLoader|undefined,revision:string){
  const owner=useRef('');
  const pool=useRef<DistributionPool<HeaderSummary>|null>(null),latest=useRef({columns,view,load});latest.current={columns,view,load};
  const [,refresh]=useState(0),wanted=JSON.stringify(columns),filters=JSON.stringify(view.table_filters);
  const key=JSON.stringify([enabled,revision,filters]);
  useEffect(()=>{
    if(!enabled||!latest.current.load)return;
    const current=new DistributionPool<HeaderSummary>((column,signal)=>latest.current.load!(column,latest.current.view,signal),()=>refresh(n=>n+1));
    pool.current=current;owner.current=key;current.setWanted(latest.current.columns);
    return()=>{current.dispose();if(pool.current===current)pool.current=null;};
  },[enabled,revision,filters]);
  useEffect(()=>pool.current?.setWanted(enabled?columns:[]),[wanted,enabled]);
  return {get:(column:string)=>owner.current===key?pool.current?.get(column):undefined,retry:(column:string)=>pool.current?.retry(column)};
}
export function HeaderSummaryCell({column,entry,retry}:{column:string;entry?:DistributionEntry<HeaderSummary>;retry:()=>void}){
  if(entry?.error)return <button type="button" className="header-summary-retry" aria-label={tr`Retry summary: ${column}`} title={t('Distribution could not be loaded.')} onClick={retry}><RotateCcw size={14}/></button>;
  const data=entry?.value;
  if(!data)return <span className="header-summary-loading" aria-label={t('Loading distribution…')}/>;
  if(!data.valid_count||data.status!=='ready')return <span className="header-summary-note">{t('No valid values')}</span>;
  const items=data.kind==='numeric'?data.bins.map(bin=>({label:`[${bin.lower}, ${bin.upper}${bin.upper_inclusive?']':')'}`,count:bin.count})):data.categories.map(item=>({label:item.value,count:item.count}));
  if(data.other_count)items.push({label:t('Other categories'),count:data.other_count});
  const maximum=Math.max(1,...items.map(item=>item.count));
  const basis=data.coverage==='full'?t('All rows'):t('Random sample');
  const description=`${column} · ${basis} · ${data.analyzed_rows}\n${items.map(item=>`${item.label}: ${item.count}`).join('\n')}\n${t('Missing values')}: ${data.missing_count}`;
  return <div className="header-summary-content" title={description}><svg viewBox="0 0 136 34" role="img" aria-label={description}>{items.map((item,index)=><rect key={index} x={index*136/items.length} width={Math.max(1,136/items.length-2)} y={34-item.count/maximum*32} height={item.count/maximum*32}/>)}</svg><span>{basis} · {data.analyzed_rows.toLocaleString()}</span></div>;
}
