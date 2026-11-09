import {hasZeroMeasurementOrigin} from './distributionPresentation';
import {coordinateDomain,densityCoordinateDomain,projectedInterval,aggregateXDomain} from './coordinateScale';
import type { ChartConfig, ChartResult, ChartSelection, CrossFilter } from '../../types';
export type BrushArea = { panelId?:string; range?:number[]|number[][]; coordRange?: number[] | number[][]; xAxisIndex?: number; yAxisIndex?: number };
export type BrushMode = 'rect' | 'lineX' | 'lineY';
export type BrushAxisEndpoints={values:number[];pixels:number[]};
/** Correct only endpoints physically covered by a rectangular pixel brush. Only one IEEE pixel ULP tolerates the renderer’s clipping round-trip; no data epsilon. */
export function brushAreaWithAxisEndpoints(area:BrushArea,axes:(BrushAxisEndpoints|undefined)[]):BrushArea {
 const valid=(v:unknown):v is number[]=>Array.isArray(v)&&v.length===2&&v.every(Number.isFinite);
 if(!area.coordRange||!area.range||!valid(area.coordRange[0])||!valid(area.coordRange[1])||!valid(area.range[0])||!valid(area.range[1]))return area;
 const adjacent=(pixel:number,up:boolean)=>{if(pixel===0)return up?Number.MIN_VALUE:-Number.MIN_VALUE;const view=new DataView(new ArrayBuffer(8));view.setFloat64(0,pixel);view.setBigUint64(0,view.getBigUint64(0)+((pixel>0)===up?1n:-1n));return view.getFloat64(0);};
 const coordRange=(area.coordRange as number[][]).map((coords,index)=>{
  const axis=axes[index];if(!axis||!valid(axis.values)||!valid(axis.pixels))return [...coords];
  const pixels=(area.range as number[][])[index],lo=Math.min(...pixels),hi=Math.max(...pixels);
  let lower=Math.min(...coords),upper=Math.max(...coords);
  axis.pixels.forEach((pixel,i)=>{if(adjacent(pixel,true)>=lo&&adjacent(pixel,false)<=hi){lower=Math.min(lower,axis.values[i]);upper=Math.max(upper,axis.values[i]);}});
  return [lower,upper];
 });
 return {...area,coordRange};
}

const aggregates = new Set(['bar','line','area','horizontal','histogram','stacked','grouped','percent_stacked','stacked_area','multi_line','combo','pareto','bullet','interval','waterfall','box','violin','matrix_heatmap','kde','ecdf','dumbbell','candlestick']);
export function brushMode(config: ChartConfig, data: ChartResult): BrushMode | null {
  if(config.kind==='forest'||config.kind==='missingness'||config.kind==='pacf'||config.kind==='qq'||config.kind==='gantt'||config.kind==='network')return null;
  if(config.kind==='acf')return null;
  if(config.kind==='kde'&&data.distribution_summary&&!hasZeroMeasurementOrigin(data.distribution_summary))return null;
  if(config.kind==='bump')return data.x_axis_type==='time'?'lineX':null;
  if (['scatter','bubble','scatter_matrix','density2d','geo','matrix_heatmap'].includes(config.kind)) return 'rect';
  return aggregates.has(config.kind) && (data.selections?.some(s=>s.conditions.length) || ['kde','ecdf'].includes(config.kind)) ? ['horizontal','dumbbell'].includes(config.kind)?'lineY':'lineX' : null;
}
const range = (column:string, values:number[]):CrossFilter => ({column,operator:'range',lower:Math.min(...values),upper:Math.max(...values)});
/** Union only canonical native predicates; display labels never become source identities. */
function unionNativeConditions(predicates:CrossFilter[]):CrossFilter|null {
 if(!predicates.length||predicates.some(p=>p.column!==predicates[0].column))return null;
 if(predicates.every(p=>p.operator==='in')){
  if(predicates.some(p=>!p.values?.length))return null;
  const values=[...new Set(predicates.flatMap(p=>p.values||[]))];
  return values.length<=200?{column:predicates[0].column,operator:'in',values}:null;
 }
 if(!predicates.every(p=>p.operator==='range'&&Number.isFinite(p.lower)&&Number.isFinite(p.upper)&&p.lower!<=p.upper!&&!(p.lower===p.upper&&p.upper_inclusive===false)))return null;
 const sorted=[...predicates].sort((a,b)=>a.lower!<b.lower!?-1:a.lower!>b.lower!?1:0);let end=sorted[0].upper!;
 for(const p of sorted){if(p.lower!>end)return null;end=Math.max(end,p.upper!);}
 return {...sorted[0],upper:end,upper_inclusive:sorted.some(p=>p.upper===end&&p.upper_inclusive!==false)};
}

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
      const selectedGroups=groups.filter((_,i)=>i>=Math.ceil(lo)&&i<=Math.floor(hi));
      if(!x||!selectedGroups.length)return null;
      const predicates:CrossFilter[]=[];
      for(const group of selectedGroups){
        const original=(data.data as {group:unknown}[]).flatMap((row,index)=>row.group===group?(data.selections?.[index]?.conditions.slice(1).filter(condition=>condition.column===config.group)||[]):[]);
        if(!original.length)return null;
        predicates.push(...original);
      }
      const group=unionNativeConditions(predicates);if(!group)return null;
      const conditions=[...x.conditions,group];
      return {conditions,label:selectionLabel(conditions,config,data),bounds:coords as [[number,number],[number,number]]};
    }
    let x=config.x,y=config.y;
    if(config.kind==='scatter_matrix'){
      const dims=data.dimensions||[],index=area.xAxisIndex??Number(area.panelId?.match(/^grid--prism-grid-(\d+)$/)?.[1]);
      x=dims[index%dims.length]?.name;y=dims[Math.floor(index/dims.length)]?.name;
      if(!x||!y)return null;
    }
    if(['scatter','bubble','density2d'].includes(config.kind)){
      const rows=data.data as {x:number;y:number;x_end?:number;y_end?:number}[],density=config.kind==='density2d';
      const xd=density?densityCoordinateDomain(rows.flatMap(row=>[row.x,row.x_end??row.x])):{...coordinateDomain(rows.map(row=>row.x)),origin:0},yd=density?densityCoordinateDomain(rows.flatMap(row=>[row.y,row.y_end??row.y])):{...coordinateDomain(rows.map(row=>row.y)),origin:0};
      conditions=[data.x_axis_type==='time'?range(x,coords[0]):{column:x,operator:'range',...projectedInterval(coords[0],xd.factor,xd.origin)},data.y_axis_type==='time'?range(y,coords[1]):{column:y,operator:'range',...projectedInterval(coords[1],yd.factor,yd.origin)}];
    }
    else conditions=[range(x,coords[0]),range(y,coords[1])];
  }else{
    if(!valid(coords))return null;
    const [lo,hi]=[...coords].sort((a,b)=>a-b);
    if(config.kind==='ecdf'){const factor=coordinateDomain((data.data as {x:number}[]).map(row=>row.x)).factor;conditions=[{column:config.y,operator:'range',...projectedInterval(coords,factor)}];}
    else if(config.kind==='kde'){const m=data.distribution_summary;conditions=[m&&hasZeroMeasurementOrigin(m)?{column:config.y,operator:'range',...projectedInterval(coords,m.measurement_coordinate_scale)}:range(config.y,coords)];}
    else if(data.x_axis_type && data.x_axis_type!=='category'){const projection=aggregateXDomain(config.kind,data);conditions=[projection&&projection.factor!==1?{column:config.x,operator:'range',...projectedInterval(coords,projection.factor)}:range(config.x,coords)];}
    else {
      const rows=data.data as {x?:unknown;label?:unknown}[];
      const keys=[...new Set(rows.map(row=>data.extended?row.x??row.label:row.label))];
      const selected=keys.filter((_,i)=>i>=Math.ceil(lo)&&i<=Math.floor(hi));
      const predicates=rows.flatMap((row,i)=>selected.includes(data.extended?row.x??row.label:row.label)?(data.selections?.[i]?.conditions.slice(0,1)||[]):[]);
      const condition=unionNativeConditions(predicates);if(!condition)return null;
      conditions=[condition];
    }
  }
  if(conditions.some(c=>c.operator==='in'&&(c.values?.length||0)>200))return null;
  return {label:selectionLabel(conditions,config,data),conditions,...(mode==='rect'&&!['scatter_matrix','geo'].includes(config.kind)?{bounds:coords as [[number,number],[number,number]]}:{})};
}

/** Keep temporal filter chips readable without changing numeric query bounds. */
export function selectionLabel(conditions:CrossFilter[],config:ChartConfig,data:ChartResult):string {
  const temporal=(column:string)=>data.dimensions?.some(d=>d.name===column&&d.type==='time')||(column===config.x&&data.x_axis_type==='time')||(column===config.y&&data.y_axis_type==='time');
  const tightDensity=(column:string)=>{
    if(config.kind!=='density2d'||temporal(column))return false;
    const rows=data.data as {x:number;x_end:number;y:number;y_end:number}[];
    const values=column===config.x?rows.flatMap(row=>[row.x,row.x_end]):column===config.y?rows.flatMap(row=>[row.y,row.y_end]):[];
    return densityCoordinateDomain(values).origin!==0;
  };
  const xProjection=aggregateXDomain(config.kind,data);
  const format=(column:string,value:number|null|undefined)=>{if(value==null)return '';if(temporal(column)){const date=new Date(value);if(Number.isFinite(date.getTime()))return date.toISOString();}if(Number.isFinite(value)&&(tightDensity(column)||column===config.x&&!!xProjection&&xProjection.factor!==1))return String(value);return Number(value.toPrecision(6)).toString();};
  return conditions.map(c=>`${c.column}: ${c.operator==='in'?c.values?.map(v=>v??'∅').join(', '):`${format(c.column,c.lower)}–${format(c.column,c.upper)}`}`).join(' · ');
}

/** Replay only display geometry from raw predicates after density origins change. */
export function densitySelectionForDisplay(config:ChartConfig,data:ChartResult,selection:ChartSelection|null|undefined){
 if(config.kind!=='density2d'||!selection?.bounds)return selection;
 const rows=data.data as {x:number;x_end:number;y:number;y_end:number}[];
 const bounds=[['x',config.x,data.x_axis_type],['y',config.y,data.y_axis_type]].map(([axis,column,type])=>{
  const condition=selection.conditions.find(c=>c.column===column&&c.operator==='range');
  if(!condition||!Number.isFinite(condition.lower)||!Number.isFinite(condition.upper)||condition.upper_inclusive===false&&condition.lower===condition.upper)return null;
  if(type==='time')return [condition.lower!,condition.upper!];
  const values=rows.flatMap(row=>axis==='x'?[row.x,row.x_end]:[row.y,row.y_end]),domain=densityCoordinateDomain(values);
  if(condition.upper!<domain.rawMin||condition.lower!>domain.rawMax)return null;
  const projected=[Math.max(condition.lower!,domain.rawMin),Math.min(condition.upper!,domain.rawMax)].map(value=>(value-domain.origin)/domain.factor);
  return projected.every(Number.isFinite)?projected:null;
 });
 return {...selection,bounds:bounds.every(Boolean)?bounds as [[number,number],[number,number]]:undefined};
}
