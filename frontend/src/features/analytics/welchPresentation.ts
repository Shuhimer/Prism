import type {AnalysisResult,Cell,ResultTable} from '../../types';
export const welchStatus=(value:unknown)=>({computed:'Test available',finite:'Finite p-value',underflow:'Numerical underflow',unavailable_group_size:'Insufficient group observations',unavailable_zero_variance:'Zero within-group variance',unavailable_numerical:'Numerical test unavailable',eligible:'Eligible'} as Record<string,string>)[String(value)]||String(value??'');
const headers:Record<string,string>={label:'Group',source_rows:'Source rows',valid_rows:'Valid rows',excluded_rows:'Excluded rows',n:'Observations',mean:'Mean',mean_text:'Mean text',mean_status:'Mean status',variance:'Sample variance',variance_text:'Variance text',variance_status:'Variance status',eligible:'Eligible',eligibility_status:'Group eligibility',reasons:'Eligibility reasons',test_status:'Test availability',p_status:'P-value status',group_counts:'Group observation counts'};
export function welchTablePresentation(table:ResultTable,t:(key:string)=>string):ResultTable{
 const order=table.title==='Per-column results'?['column','p-value','p-value (Holm)','test_status','p_status','F','df1','df2','group_counts']:[];
 const keys=[...order.filter(key=>table.columns.includes(key)),...table.columns.filter(key=>!order.includes(key))];
 return {...table,columns:keys.map(key=>headers[key]||key),rows:table.rows.map(row=>({...row,...Object.fromEntries(keys.map(key=>[headers[key]||key,['test_status','p_status','eligibility_status'].includes(key)?t(welchStatus(row[key])):key==='label'?JSON.stringify(row[key]):row[key]??null]))}))};
}
export function welchCellText(column:string,value:Cell,row:Record<string,Cell>,t:(key:string)=>string){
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
