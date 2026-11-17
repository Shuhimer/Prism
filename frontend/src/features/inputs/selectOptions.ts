export type SearchOption={value:string;label:string;disabledReason?:string};
/** Closed pickers do no search work; normalize the query once per change. */
export function selectOptions(options:readonly SearchOption[],query:string,empty:string,open:boolean) {
  if(!open)return {matches:[] as SearchOption[],choices:[] as SearchOption[]};
  const term=query.trim().toLocaleLowerCase();
  const matches=term?options.filter(option=>`${option.label} ${option.value}`.toLocaleLowerCase().includes(term)):[...options];
  return {matches,choices:term?matches:[{value:'',label:empty},...matches.filter(option=>option.value!=='')]};
}
