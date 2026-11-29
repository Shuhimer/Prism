import type {ReactNode} from 'react';

export type SearchOption={value:string;label:string;disabledReason?:string;leadingIcon?:ReactNode;group?:string;searchText?:string};
/** Closed pickers do no search work; normalize the query once per change. */
export function selectOptions(options:readonly SearchOption[],query:string,empty:string,open:boolean,required=false) {
  if(!open)return {matches:[] as SearchOption[],choices:[] as SearchOption[]};
  const term=query.trim().toLocaleLowerCase();
  const matches=term?options.filter(option=>`${option.label} ${option.value} ${option.group||''} ${option.searchText||''}`.toLocaleLowerCase().includes(term)):[...options];
  return {matches,choices:required?matches.filter(option=>option.value!==''):term?matches:[{value:'',label:empty},...matches.filter(option=>option.value!=='')]};
}

/** Group order follows the source catalog, with a flat order for listbox keyboard navigation. */
export function catalogOptions(options:readonly SearchOption[]) {
  const groups=new Map<string,SearchOption[]>();
  for(const option of options){const group=option.group||'';if(!groups.has(group))groups.set(group,[]);groups.get(group)!.push(option);}
  return Array.from(groups.values()).flat();
}

/** A bounded page that always contains the active keyboard option. */
export function optionWindow<T>(choices:readonly T[],active:number,size=100) {
  const start=Math.floor(Math.max(0,Math.min(active,choices.length-1))/size)*size;
  return {start,visible:choices.slice(start,start+size),hasPrevious:start>0,hasNext:start+size<choices.length};
}
