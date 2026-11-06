import {useEffect,useRef,useState} from 'react';
import {api,post} from '../../api';
import type {Distribution,DistributionScope} from './distribution';
import {DistributionPool} from './distributionPool';
/** The parent remounts for workspace/dataset/version changes. No cross-user cache. */
export function useDistributions(datasetId:string,columns:string[],scope:DistributionScope){
  const pool=useRef<DistributionPool<Distribution>|null>(null);
  const wanted=JSON.stringify(columns);
  const latest=useRef(columns);latest.current=columns;
  const [,refresh]=useState(0);
  useEffect(()=>{
    const current=new DistributionPool<Distribution>(async(column,signal)=>{
      const value=await api<Distribution>(`/datasets/${encodeURIComponent(datasetId)}/distribution`,{...post({column,bins:12,top_n:10,...scope}),signal});
      if(value.dataset_id!==datasetId||value.column!==column)throw new Error('Distribution identity mismatch');
      return value;
    },()=>refresh(value=>value+1));
    pool.current=current;current.setWanted(latest.current);
    return()=>{current.dispose();if(pool.current===current)pool.current=null;};
  },[datasetId,scope.mode,scope.row_limit]);
  useEffect(()=>pool.current?.setWanted(columns),[wanted]);
  return {get:(column:string)=>pool.current?.get(column),retry:(column:string)=>pool.current?.retry(column)};
}
