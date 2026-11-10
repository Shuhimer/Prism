import type {ChartConfig,Dataset} from '../../types';

export const MAX_BATCH_CHARTS=100;
export const batchChartKinds=new Set(['scatter','bubble','density2d','line','area','bar','horizontal','stacked','grouped','percent_stacked','stacked_area','multi_line']);
export function batchColumns(dataset:Dataset|null,kind:string){
 return (dataset?.columns||[]).filter(column=>!['scatter','bubble','density2d'].includes(kind)||column.numeric||/^(DATE$|TIMESTAMP)/i.test(column.dtype.trim())).map(column=>column.name);
}
/** Each result is a normal chart: independent native axis interpretation and filters. */
export function batchConfigs(config:ChartConfig,names:string[],available:string[]):ChartConfig[]{
 const allowed=new Set(available);
 return [...new Set(names)].filter(name=>allowed.has(name)).slice(0,MAX_BATCH_CHARTS).map(x=>({...config,x,x_type:'auto',title:`${config.title||config.kind} · ${x}`.slice(0,120)}));
}
