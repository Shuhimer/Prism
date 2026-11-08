import type {AnalysisResult,Cell,ResultTable} from '../../types';
export type KsGroup={label:string;source_rows?:number;eligible_rows?:number;selected_rows:number};
export const ksMethodLabel=(value:unknown)=>({auto:'Automatic calculation',exact:'Exact calculation',asymp:'Asymptotic calculation'} as Record<string,string>)[String(value)]||String(value??'');
export const ksStatusLabel=(value:unknown)=>({finite:'Finite p-value',underflow:'Numerical underflow',zero_approximation:'Asymptotic approximation zero',unavailable_error:'P-value unavailable'} as Record<string,string>)[String(value)]||String(value??'');
const headers:Record<string,string>={p_status:'P-value status',requested_p_method:'Requested calculation',actual_p_method:'Applied calculation',group_counts:'Group sizes (source / eligible / selected)'};
/** Clone only this method's known protocol columns; never translate arbitrary dataset strings. */
export function ksTablePresentation(table:ResultTable,translate:(key:string)=>string):ResultTable{
 if(!table.columns.some(column=>Object.hasOwn(headers,column)))return table;
 const order=table.title==='Per-column results'?['column','p-value','p_status','p-value (Holm)','actual_p_method','requested_p_method','group_counts']:[];
 const keys=[...order.filter(key=>table.columns.includes(key)),...table.columns.filter(key=>!order.includes(key))];
 return {...table,columns:keys.map(key=>headers[key]||key),rows:table.rows.map(row=>({...row,...Object.fromEntries(keys.map(key=>[headers[key]||key,key==='p_status'?translate(ksStatusLabel(row[key])):['requested_p_method','actual_p_method'].includes(key)?translate(ksMethodLabel(row[key])):row[key]??null]))}))};
}
export function ksCellText(column:string,value:Cell,row:Record<string,Cell>,translate:(key:string)=>string):string|undefined{
 if(value===0&&/^(p-value|p_value)( \(Holm\))?$/.test(column)){
  if(row.p_status==='underflow')return `0 · ${translate('Numerical underflow')}`;
  if(row.p_status==='zero_approximation')return `0 · ${translate('Asymptotic zero')}`;
 }
 if(column==='p_status')return translate(ksStatusLabel(value));
 if(['requested_p_method','actual_p_method'].includes(column))return translate(ksMethodLabel(value));
 return undefined;
}
export function ksMetricText(result:AnalysisResult,metric:{label:string;value:number|null},translate:(key:string)=>string){
 if(result.method!=='ks_2samp'||!metric.label.startsWith('p-value'))return null;
 if(result.ks_test?.p_status==='underflow')return translate('Below numerical precision');
 if(result.ks_test?.p_status==='zero_approximation')return translate('Asymptotic approximation zero');
 if(result.ks_test?.p_status==='unavailable_error')return translate('P-value unavailable');
 return null;
}
