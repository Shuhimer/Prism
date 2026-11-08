import type {ResultTable} from '../../types';
const headers:Record<string,string>={mean_membership_strength:'Mean membership strength',noise_count:'Noise observations',noise_fraction:'Noise fraction',fitted_rows:'Fitted rows',cluster:'Cluster',feature:'Feature',count:'Count',fraction:'Fraction',mean:'Mean',status:'Numeric status',text:'Value text',step:'Merge step',distance:'Linkage distance',merged_size:'Merged observation count'};
const statuses:Record<string,string>={finite:'Finite value',overflow:'Exceeds numeric range',underflow:'Below numeric range'};
export function agglomerativeTablePresentation(table:ResultTable,t:(key:string)=>string):ResultTable{
 return {...table,columns:table.columns.map(key=>headers[key]||key),rows:table.rows.map(row=>Object.fromEntries(table.columns.map(key=>[headers[key]||key,key==='status'?t(statuses[String(row[key])]||String(row[key])):row[key]??null])))};
}
