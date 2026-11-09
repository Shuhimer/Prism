import {compareNumericCells} from './numericCell';
import type {TableCell,TableColumnKind,TableView,TableFilter} from './tableView';
export type HeaderSummary={kind:'numeric'|'categorical';status:'ready'|'unavailable';analyzed_rows:number;coverage:string;observation_basis?:string;reason?:string;valid_count:number;missing_count:number;invalid_count:number;bins:{lower:number;upper:number;filter_lower?:string;filter_upper?:string;count:number;upper_inclusive:boolean}[];categories:{value:string;count:number;percentage:number}[];other_count:number;category_total?:number;category_offset?:number;has_more_categories?:boolean};
export type HeaderSummaryOptions={offset?:number;search?:string};
export type HeaderSummaryLoader=(column:string,view:TableView,signal:AbortSignal,options?:HeaderSummaryOptions)=>Promise<HeaderSummary>;
/** Complete local results only. Remote tables must inject a server summary loader. */
export function summarizeHeader(values:TableCell[],kind:TableColumnKind,options?:HeaderSummaryOptions):HeaderSummary {
  const usable=values.filter(value=>value!=null),numeric=kind==='numeric';
  const rawNumbers=numeric?usable.filter(value=>compareNumericCells(value,value)!==null):[];
  const numbers=rawNumbers.map(Number);
  const base:HeaderSummary={kind:numeric?'numeric':'categorical',status:'ready',analyzed_rows:values.length,coverage:'full',observation_basis:'all',valid_count:numeric?numbers.length:usable.length,missing_count:values.length-usable.length,invalid_count:numeric?usable.length-numbers.length:0,bins:[],categories:[],other_count:0};
  const unavailable=()=>({...base,status:'unavailable' as const,reason:'Local histogram coordinates cannot represent this numeric range. Exact sorting and filtering remain available.'});
  if(numeric&&numbers.length){
    if(numbers.some((value,i)=>!Number.isFinite(value)||(value===0&&compareNumericCells(rawNumbers[i],0)!==0)))return unavailable();
    let low=Infinity,high=-Infinity;for(const value of numbers){low=Math.min(low,value);high=Math.max(high,value);}
    if(!Number.isFinite(high-low))return unavailable();
    const count=low===high?1:8,edges=Array.from({length:count+1},(_,i)=>low*(1-i/count)+high*(i/count));
    if(edges.some(value=>!Number.isFinite(value)))return unavailable();
    base.bins=Array.from({length:count},(_,i)=>({lower:edges[i],upper:edges[i+1],count:0,upper_inclusive:i===count-1}));
    if(rawNumbers.some(value=>typeof value==='string')){
      const sorted=[...rawNumbers].sort((a,b)=>compareNumericCells(a,b)??0);
      base.bins=base.bins.map((bin,i)=>({...bin,filter_lower:i===0?String(sorted[0]):String(bin.lower),filter_upper:i===base.bins.length-1?String(sorted.at(-1)):String(bin.upper)}));
      for(const value of rawNumbers){const i=base.bins.findIndex(bin=>{const lo=compareNumericCells(value,bin.filter_lower!),hi=compareNumericCells(value,bin.filter_upper!);return lo!==null&&hi!==null&&lo>=0&&(hi<0||bin.upper_inclusive&&hi===0);});if(i>=0)base.bins[i].count++;}
    }else for(const value of numbers){const i=base.bins.findIndex(bin=>value>=bin.lower&&(value<bin.upper||(bin.upper_inclusive&&value<=bin.upper)));if(i>=0)base.bins[i].count++;}
  }else if(!numeric){
    const counts=new Map<string,number>();for(const value of usable){const text=String(value);counts.set(text,(counts.get(text)||0)+1);}
    const sorted=[...counts].filter(([value])=>!options?.search||value.toLowerCase().includes(options.search.toLowerCase())).sort((a,b)=>b[1]-a[1]||(a[0]<b[0]?-1:a[0]>b[0]?1:0));
    const offset=options?.offset||0,limit=options?50:10;
    base.category_total=sorted.length;base.category_offset=offset;base.has_more_categories=offset+limit<sorted.length;
    base.categories=sorted.slice(offset,offset+limit).map(([value,count])=>({value,count,percentage:values.length?100*count/values.length:0}));
    base.other_count=usable.length-base.categories.reduce((sum,item)=>sum+item.count,0);
  }
  return base;
}

/** Snap brush ends to bin bounds; only the last histogram bin includes its upper bound. */
export function summarySelection(column:string,data:HeaderSummary,start:number,end=start):TableFilter[] {
  const first=Math.min(start,end),last=Math.max(start,end);
  const count=data.kind==='numeric'?data.bins.length:Math.min(10,data.categories.length);
  if(!Number.isInteger(first)||first<0||last>=count)return [];
  if(data.kind==='numeric') {
    const lower=data.bins[first],upper=data.bins[last];if(!lower||!upper)return [];
    return [{column,operator:'gte',value:lower.filter_lower??String(lower.lower)},{column,operator:upper.upper_inclusive?'lte':'lt',value:upper.filter_upper??String(upper.upper)}];
  }
  const categories=data.categories.slice(0,10);
  const selected=categories.slice(first,last+1).map(item=>item.value);
  return selected.length?[{column,operator:'in',value:'',values:selected}]:[];
}
export function summaryTick(value:number,locale='en'):string {
  return new Intl.NumberFormat(locale,{maximumSignificantDigits:3,notation:Math.abs(value)>=1e12||(Math.abs(value)>0&&Math.abs(value)<.01)?'scientific':Math.abs(value)>=10000?'compact':'standard'}).format(value);
}

export function categoryTick(value:string):string {
  const chars=[...value];return chars.length>3?`…${chars.slice(-2).join('')}`:value;
}
