import type {TableCell,TableColumnKind,TableView} from './tableView';
export type HeaderSummary={kind:'numeric'|'categorical';status:'ready'|'unavailable';analyzed_rows:number;coverage:string;observation_basis?:string;valid_count:number;missing_count:number;invalid_count:number;bins:{lower:number;upper:number;count:number;upper_inclusive:boolean}[];categories:{value:string;count:number;percentage:number}[];other_count:number};
export type HeaderSummaryLoader=(column:string,view:TableView,signal:AbortSignal)=>Promise<HeaderSummary>;
/** Complete local results only. Remote tables must inject a server summary loader. */
export function summarizeHeader(values:TableCell[],kind:TableColumnKind):HeaderSummary {
  const usable=values.filter(value=>value!=null),numeric=kind==='numeric';
  const numbers=numeric?usable.filter((value):value is number=>typeof value==='number'&&Number.isFinite(value)):[];
  const base:HeaderSummary={kind:numeric?'numeric':'categorical',status:'ready',analyzed_rows:values.length,coverage:'full',observation_basis:'all',valid_count:numeric?numbers.length:usable.length,missing_count:values.length-usable.length,invalid_count:numeric?usable.length-numbers.length:0,bins:[],categories:[],other_count:0};
  if(numeric&&numbers.length){
    let low=Infinity,high=-Infinity;for(const value of numbers){low=Math.min(low,value);high=Math.max(high,value);}
    const count=low===high?1:8,edges=Array.from({length:count+1},(_,i)=>low*(1-i/count)+high*i/count);
    base.bins=Array.from({length:count},(_,i)=>({lower:edges[i],upper:edges[i+1],count:0,upper_inclusive:i===count-1}));
    for(const value of numbers){const i=base.bins.findIndex(bin=>value>=bin.lower&&(value<bin.upper||(bin.upper_inclusive&&value<=bin.upper)));if(i>=0)base.bins[i].count++;}
  }else if(!numeric){
    const counts=new Map<string,number>();for(const value of usable){const text=String(value);counts.set(text,(counts.get(text)||0)+1);}
    base.categories=[...counts].sort((a,b)=>b[1]-a[1]||(a[0]<b[0]?-1:a[0]>b[0]?1:0)).slice(0,6).map(([value,count])=>({value,count,percentage:values.length?100*count/values.length:0}));
    base.other_count=usable.length-base.categories.reduce((sum,item)=>sum+item.count,0);
  }
  return base;
}
