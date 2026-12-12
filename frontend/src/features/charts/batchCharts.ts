import type {ChartConfig,Dataset} from '../../types';
import {chartQueryKey} from './builderContract';

export const MAX_BATCH_CHARTS=100;
export const BATCH_CHART_GAP=16;
const AUTO_CARD_WIDTH=360;
const MANUAL_CARD_WIDTH=220;

export function batchColumnCount(width:number, chartCount:number, preference:string){
 const automatic=preference==='auto';
 const minimum=automatic?AUTO_CARD_WIDTH:MANUAL_CARD_WIDTH;
 const capacity=Math.max(1,Math.floor((width+BATCH_CHART_GAP)/(minimum+BATCH_CHART_GAP)));
 return Math.max(1,Math.min(chartCount,capacity,automatic?Infinity:Number(preference)));
}

export const batchChartKinds=new Set(['scatter','bubble','density2d','line','area','bar','horizontal','stacked','grouped','percent_stacked','stacked_area','multi_line']);
export function batchColumns(dataset:Dataset|null,config:Pick<ChartConfig,'kind'|'aggregation'>){
 const points=['scatter','bubble','density2d'].includes(config.kind);
 return (dataset?.columns||[]).filter(column=>column.numeric||(points?/^(DATE$|TIMESTAMP)/i.test(column.dtype.trim()):config.aggregation==='count')).map(column=>column.name);
}
/** Each result is a normal chart: independent native axis interpretation and filters. */
type TitleFormatter = (config:ChartConfig) => ChartConfig;
export function batchConfigs(config:ChartConfig,names:string[],available:string[],formatAutomaticTitle:TitleFormatter):ChartConfig[]{
 const allowed=new Set(available);
 return [...new Set(names)].filter(name=>allowed.has(name)).slice(0,MAX_BATCH_CHARTS).map(y=>{
  const chart={...config,y,measures:[]};
  if(config.auto_title)return formatAutomaticTitle(chart);
  return {...chart,title:`${config.title||config.kind} · ${y}`.slice(0,120)};
 });
}

export type BuilderSelection={scope:string;names:string[];charts?:ChartConfig[];active_index?:number};
export function builderSelectionCharts(selection:BuilderSelection|null|undefined,dataset:Dataset|null,config:ChartConfig,formatAutomaticTitle:TitleFormatter):ChartConfig[]{
 if(!selection||!dataset)return [];
 if(selection.charts)return selection.scope===dataset.id?selection.charts:[];
 if(selection.scope!==`${dataset.id}:${config.kind}`||!batchChartKinds.has(config.kind)||config.metric)return [];
 return batchConfigs(config,selection.names,batchColumns(dataset,config),formatAutomaticTitle);
}
/** Preserve every supported proposal chart; never silently discard cross-source artifacts. */
export function builderProposalSelection(charts:ChartConfig[],datasetId:string,sourceIds?:string[]):BuilderSelection|null{
 if(!charts.length||charts.length>MAX_BATCH_CHARTS)throw Error('A builder collection requires 1 to 100 charts.');
 if(sourceIds?.length&&sourceIds.length!==charts.length)throw Error('Chart source IDs must match the chart collection.');
 if(sourceIds?.some(id=>id!==datasetId)||charts.length>1&&charts.some(chart=>chart.metric))throw Error('Open mixed-dataset or metric collections in a dashboard.');
 return charts.length>1?{scope:datasetId,names:[],charts:JSON.parse(JSON.stringify(charts)) as ChartConfig[],active_index:0}:null;
}

/** Keep cached previews alive when a multi-Y template becomes an editable collection. */
export function batchPreviewKeys(charts:ChartConfig[]):string[]{
 const occurrences=new Map<string,number>();
 return charts.map(chart=>{const identity=chartQueryKey(chart);const index=occurrences.get(identity)||0;occurrences.set(identity,index+1);return JSON.stringify([identity,index]);});
}
