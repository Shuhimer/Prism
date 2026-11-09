import type {AnalysisResult,Cell,ResultTable} from '../../types';
export const welchStatus=(value:unknown)=>({computed:'Test available',finite:'Finite p-value',underflow:'Numerical underflow',unavailable_group_size:'Insufficient group observations',unavailable_zero_variance:'Zero within-group variance',unavailable_numerical:'Numerical test unavailable',eligible:'Eligible',degenerate_empirical:'Degenerate empirical interval'} as Record<string,string>)[String(value)]||String(value??'');
const headers:Record<string,string>={feature:'Feature',first_group:'First group',second_group:'Second group',n_first:'First group observations',n_second:'Second group observations',estimate:'Mean effect',standard_error:'Standard error',df:'df',statistic:'t',p_value:'p-value',p_value_holm:'p-value (Holm)',ci_lower:'CI lower',ci_upper:'CI upper',confidence_level:'Confidence level',coverage:'Coverage',interval_status:'Interval status',direction:'Effect direction',label:'Group',source_rows:'Source rows',valid_rows:'Valid rows',excluded_rows:'Excluded rows',n:'Observations',mean:'Mean',mean_text:'Mean text',mean_status:'Mean status',variance:'Sample variance',variance_text:'Variance text',variance_status:'Variance status',eligible:'Eligible',eligibility_status:'Group eligibility',reasons:'Eligibility reasons',test_status:'Test availability',p_status:'P-value status',group_counts:'Group observation counts'};
export function welchTablePresentation(table:ResultTable,t:(key:string)=>string):ResultTable{
 const order=table.title==='Per-column results'?['column','p-value','p-value (Holm)','test_status','p_status','F','df1','df2','group_counts']:[];
 const name=(key:string)=>headers[key]||(/_(status|text)$/.test(key)?`${t(headers[key.replace(/_(status|text)$/,'')]||key.replace(/_(status|text)$/,''))} · ${t(key.endsWith('_status')?'Numeric status':'Value text')}`:key);
 const keys=[...order.filter(key=>table.columns.includes(key)),...table.columns.filter(key=>!order.includes(key))];
 return {...table,columns:keys.map(name),rows:table.rows.map(row=>({...row,...Object.fromEntries(keys.map(key=>[name(key),['test_status','p_status','eligibility_status','interval_status'].includes(key)?t(welchStatus(row[key])):key.endsWith('_status')?t(row[key]==null?'Unavailable':row[key]==='finite'?'Finite value':row[key]==='overflow'?'Exceeds numeric range':row[key]==='underflow'?'Below numerical precision':String(row[key]).startsWith('unavailable')?'Unavailable':String(row[key])):key==='label'?JSON.stringify(row[key]):row[key]??null]))}))};
}
export function welchCellText(column:string,value:Cell,row:Record<string,Cell>,t:(key:string)=>string){
 const key=Object.keys(headers).find(key=>headers[key]===column)||column,status=row[`${key}_status`],text=row[`${key}_text`];
 if(status==='overflow'||status==='underflow')return `${text??'—'} · ${t(status==='overflow'?'Exceeds numeric range':'Below numerical precision')}`;
 if(typeof status==='string'&&status.startsWith('unavailable'))return t('Unavailable');
 if(['estimate','ci_lower','ci_upper','standard_error'].includes(key)){if(typeof value!=='number')return String(value??'—');const span=typeof row.ci_lower==='number'&&typeof row.ci_upper==='number'?row.ci_upper-row.ci_lower:0,mag=Math.max(Math.abs(value),Math.abs(Number(row.ci_lower)||0),Math.abs(Number(row.ci_upper)||0)),digits=span>0&&mag>0?Math.min(17,Math.max(7,Math.ceil(Math.log10(mag/span))+3)):7;return Math.abs(value)>=1e6||value!==0&&Math.abs(value)<1e-4?value.toExponential(digits-1):Number(value.toPrecision(digits)).toString();}
 if(value==null&&['p-value','p-value (Holm)','p_value','Welch F','statistic','F','df1','df2','test_rows'].includes(column)&&row.test_status&&row.test_status!=='computed')return t(welchStatus(row.test_status));
 if(value===0&&['p-value','p-value (Holm)','p_value'].includes(column)&&row.p_status==='underflow')return `0 · ${t('Numerical underflow')}`;
 return undefined;
}
export function welchMetricText(result:AnalysisResult,metric:{label:string;value:number|null},t:(key:string)=>string){
 if(result.method!=='welch_anova')return null;
 if(result.welch_test?.test_status&&result.welch_test.test_status!=='computed')return t('Unavailable');
 if(metric.label==='p-value'&&result.welch_test?.p_status==='underflow')return t('Below numerical precision');
 return null;
}
