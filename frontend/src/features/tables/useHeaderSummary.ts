import {useEffect,useRef,useState} from 'react';
import {DistributionPool} from '../datasets/distributionPool';
import type {HeaderSummary,HeaderSummaryLoader} from './headerSummary';
import type {TableView} from './tableView';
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
