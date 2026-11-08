import type {ResultTable} from '../../types';
const statusLabels:Record<string,string>={edge_unavailable:'Unestimated edge',finite:'Finite value',overflow:'Exceeds numeric range',underflow:'Below numeric range'};
const componentNames:Record<string,string>={observed:'Observed',trend:'Trend',seasonal:'Seasonal',residual:'Residual'};
const headers:Record<string,string>={index:'Observation step',order:'Order column',phase:'Phase',support_count:'Phase support',units:'Units',value_text:'Value text',value_status:'Value status',model:'Decomposition model',period:'Observations per cycle',selected_rows:'Selected rows',cycles:'Selected cycles',trend_supported_rows:'Trend-supported rows',edge_null_rows:'Unestimated edge rows',reconstruction_error:'Scaled reconstruction error',displayed_component:'Displayed component'};
for(const [key,name]of Object.entries(componentNames)){headers[key]=name;headers[key+'_status']=name+' status';headers[key+'_text']=name+' text';}
/** Presentation only for this method's fixed protocol, never arbitrary user strings. */
export function seasonalTablePresentation(table:ResultTable,t:(key:string)=>string):ResultTable{
 return {...table,columns:table.columns.map(key=>headers[key]||key),rows:table.rows.map(row=>Object.fromEntries(table.columns.map(key=>{const value=row[key];return [headers[key]||key,key.endsWith('_status')?t(statusLabels[String(value)]||String(value)):key==='units'?t(value==='dimensionless'?'Dimensionless ratio':'Measurement units'):key==='model'?t(value==='multiplicative'?'Multiplicative':'Additive'):key==='displayed_component'?t(value==='seasonal'?'Seasonal component':value==='residual'?'Residual component':'Observed and trend'):value??null];})))};
}
