import {coordinateDomain,projectedInterval} from './coordinateScale';
import type { ChartConfig, ChartResult, ChartSelection, CrossFilter } from '../../types';
export type BrushArea = { panelId?:string; coordRange?: number[] | number[][]; xAxisIndex?: number; yAxisIndex?: number };
export type BrushMode = 'rect' | 'lineX' | 'lineY';
const aggregates = new Set(['bar','line','area','horizontal','histogram','stacked','grouped','percent_stacked','stacked_area','multi_line','combo','pareto','bullet','interval','waterfall','box','violin','matrix_heatmap','kde','ecdf','dumbbell','candlestick']);
export function brushMode(config: ChartConfig, data: ChartResult): BrushMode | null {
  if(config.kind==='missingness'||config.kind==='pacf'||config.kind==='qq'||config.kind==='gantt'||config.kind==='network')return null;
  if(config.kind==='acf')return null;
  if(config.kind==='bump')return data.x_axis_type==='time'?'lineX':null;
  if (['scatter','bubble','scatter_matrix','density2d','geo','matrix_heatmap'].includes(config.kind)) return 'rect';
  return aggregates.has(config.kind) && (data.selections?.some(s=>s.conditions.length) || ['kde','ecdf'].includes(config.kind)) ? ['horizontal','dumbbell'].includes(config.kind)?'lineY':'lineX' : null;
}
const range = (column:string, values:number[]):CrossFilter => ({column,operator:'range',lower:Math.min(...values),upper:Math.max(...values)});
/** Aggregate Y values are never treated as raw observations. */
export function brushSelection(config:ChartConfig,data:ChartResult,area:BrushArea):ChartSelection|null {
  const mode=brushMode(config,data), coords=area.coordRange;
  if(!mode||!coords)return null;
  const valid=(v:unknown):v is number[]=>Array.isArray(v)&&v.length===2&&v.every(Number.isFinite);
  let conditions:CrossFilter[];
  if(mode==='rect'){
    if(!valid(coords[0])||!valid(coords[1]))return null;
    if(config.kind==='matrix_heatmap'){
      const x=brushSelection({...config,kind:'bar'},data,{coordRange:coords[0]});
      const groups=[...new Set((data.data as {group:unknown}[]).map(row=>row.group))];
      const lo=Math.min(...coords[1]),hi=Math.max(...coords[1]);
      const values=groups.filter((_,i)=>i>=Math.ceil(lo)&&i<=Math.floor(hi)).map(value=>value==null?null:String(value));
      if(!x||!values.length||values.length>200)return null;
      const conditions=[...x.conditions,{column:config.group,operator:'in' as const,values}];
      return {conditions,label:selectionLabel(conditions,config,data),bounds:coords as [[number,number],[number,number]]};
    }
    let x=config.x,y=config.y;
    if(config.kind==='scatter_matrix'){
      const dims=data.dimensions||[],index=area.xAxisIndex??Number(area.panelId?.match(/^grid--prism-grid-(\d+)$/)?.[1]);
      x=dims[index%dims.length]?.name;y=dims[Math.floor(index/dims.length)]?.name;
      if(!x||!y)return null;
    }
    conditions=[range(x,coords[0]),range(y,coords[1])];
  }else{
    if(!valid(coords))return null;
    const [lo,hi]=[...coords].sort((a,b)=>a-b);
    if(config.kind==='ecdf'){const factor=coordinateDomain((data.data as {x:number}[]).map(row=>row.x)).factor;conditions=[{column:config.y,operator:'range',...projectedInterval(coords,factor)}];}
    else if(config.kind==='kde') conditions=[range(config.y,coords)];
    else if(data.x_axis_type && data.x_axis_type!=='category')conditions=[range(config.x,coords)];
    else {
      const rows=data.data as {x?:unknown;label?:unknown}[];
      const keys=[...new Set(rows.map(row=>data.extended?row.x??row.label:row.label))];
      const selected=keys.filter((_,i)=>i>=Math.ceil(lo)&&i<=Math.floor(hi));
      const predicates=rows.flatMap((row,i)=>selected.includes(data.extended?row.x??row.label:row.label)?(data.selections?.[i]?.conditions.slice(0,1)||[]):[]);
      if(!predicates.length||predicates.some(p=>p.column!==predicates[0].column))return null;
      if(predicates.every(p=>p.operator==='in'))conditions=[{column:predicates[0].column,operator:'in',values:[...new Set(predicates.flatMap(p=>p.values||[]))]}];
      else if(predicates.every(p=>p.operator==='range'&&Number.isFinite(p.lower)&&Number.isFinite(p.upper))){
        const sorted=predicates.sort((a,b)=>a.lower!-b.lower!);let end=sorted[0].upper!;
        for(const p of sorted){if(p.lower!>end)return null;end=Math.max(end,p.upper!);}
        conditions=[{...sorted[0],upper:end,upper_inclusive:sorted.some(p=>p.upper===end&&p.upper_inclusive!==false)}];
      }else return null;
    }
  }
  if(conditions.some(c=>c.operator==='in'&&(c.values?.length||0)>200))return null;
  return {label:selectionLabel(conditions,config,data),conditions,...(mode==='rect'&&!['scatter_matrix','geo'].includes(config.kind)?{bounds:coords as [[number,number],[number,number]]}:{})};
}

/** Keep temporal filter chips readable without changing numeric query bounds. */
export function selectionLabel(conditions:CrossFilter[],config:ChartConfig,data:ChartResult):string {
  const temporal=(column:string)=>data.dimensions?.some(d=>d.name===column&&d.type==='time')||(column===config.x&&data.x_axis_type==='time')||(column===config.y&&data.y_axis_type==='time');
  const format=(column:string,value:number|null|undefined)=>{if(value==null)return '';if(temporal(column)){const date=new Date(value);if(Number.isFinite(date.getTime()))return date.toISOString();}return Number(value.toPrecision(6)).toString();};
  return conditions.map(c=>`${c.column}: ${c.operator==='in'?c.values?.map(v=>v??'∅').join(', '):`${format(c.column,c.lower)}–${format(c.column,c.upper)}`}`).join(' · ');
}
