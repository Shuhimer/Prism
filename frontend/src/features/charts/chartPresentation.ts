import type {EChartsOption} from 'echarts';
import type {ChartKind,ChartPresentation} from '../../types';
import {axisDimensions,paddedAxisExtent,resolveAxisExtent,type AxisLimits,type PlotAxes} from '../analytics/analysisAxisLimits';

type Axis=Exclude<NonNullable<EChartsOption['xAxis']|EChartsOption['yAxis']>,unknown[]>;

function styleAxis<T extends Axis>(value:T|T[]|undefined,hideGrid:boolean,angle?:0|45|90){
 if(!value||(!hideGrid&&angle==null))return value;
 const update=(axis:T):T=>({
  ...axis,
  ...(hideGrid?{splitLine:{...axis.splitLine,show:false}}:{}),
  ...(angle!=null?{axisLabel:{...axis.axisLabel,rotate:angle,hideOverlap:true,width:112,overflow:'truncate'}}:{}),
 });
 return Array.isArray(value)?value.map(update):update(value);
}

/** Only a single Cartesian grid can safely reserve space for rotated ticks. */
export function presentationControls(option:EChartsOption) {
 const horizontal=option.xAxis;
 const grid=!!option.grid&&!Array.isArray(option.grid)&&!!(option.xAxis||option.yAxis);
 return {grid,category:grid&&!!horizontal&&!Array.isArray(horizontal)&&horizontal.type==='category',legend:!!option.legend};
}

// Restrict manual bounds to Cartesian measurements. Probability scales, ranks,
// multiple units and specialized diagnostic axes keep their semantic domains.
const measurementCharts=new Set<ChartKind>(['bar','horizontal','line','area','stacked','grouped','stacked_area','multi_line','scatter','bubble']);

export function measurementAxes(kind:ChartKind|undefined,option:EChartsOption):PlotAxes {
 const axes:PlotAxes={};
 if(!kind||!measurementCharts.has(kind)||!option.grid||Array.isArray(option.grid))return axes;
 for(const dimension of axisDimensions){
  const axis=option[`${dimension}Axis`];
  if(axis&&!Array.isArray(axis)&&axis.type==='value'&&axis.show!==false&&axis.axisLabel?.show!==false)axes[dimension]='value';
 }
 return axes;
}

type Extent={min:number;max:number};
function withLimits<T extends Axis>(axis:T,raw:AxisLimits,zeroBaseline:boolean):T{
 // Coordinates may be expressed in engineering units while saved limits
 // remain in original data units across dataset and filter changes.
 const factor=(axis as T & {prismDataScale?:number}).prismDataScale||1;
 const coordinate=(value:number|undefined)=>value==null?undefined:Math.max(-Number.MAX_VALUE,Math.min(Number.MAX_VALUE,value/factor));
 const limits={min:coordinate(raw.min),max:coordinate(raw.max)};
 if(limits.min===undefined&&limits.max===undefined)return axis;
 const automatic=(data:Extent)=>resolveAxisExtent(paddedAxisExtent(data,'value',zeroBaseline),limits,'value');
 return {...axis,min:limits.min??((data:Extent)=>automatic(data).min),max:limits.max??((data:Extent)=>automatic(data).max)};
}

export function applyChartPresentation(option:EChartsOption,settings:ChartPresentation,kind?:ChartKind):EChartsOption {
 const controls=presentationControls(option);
 const result={...option};
 if(controls.legend&&settings.hide_legend){
  const legend=option.legend!;
  result.legend=Array.isArray(legend)?legend.map(item=>({...item,show:false})):{...legend,show:false};
 }
 if(!controls.grid)return result;
 const angle=settings.category_label_angle;
 const rotate=controls.category&&angle!=null;
 result.xAxis=styleAxis(option.xAxis,!!settings.hide_gridlines,rotate?angle:undefined);
 result.yAxis=styleAxis(option.yAxis,!!settings.hide_gridlines);
 if(rotate&&angle!==0&&option.grid&&!Array.isArray(option.grid)){
  // ECharts measures the text of the actual categories and keeps it inside the
  // plot frame. Bound long names to avoid squeezing a compact report widget.
  result.grid={...option.grid,containLabel:true};
 }
 if(settings.axis_limits){
  const axes=measurementAxes(kind,result);
  const {x,y}=settings.axis_limits;
  const xAxis=result.xAxis,yAxis=result.yAxis;
  if(axes.x&&x&&xAxis&&!Array.isArray(xAxis))result.xAxis=withLimits(xAxis,x,kind==='horizontal');
  if(axes.y&&y&&yAxis&&!Array.isArray(yAxis))result.yAxis=withLimits(yAxis,y,['bar','stacked','grouped','area','stacked_area'].includes(kind||''));
 }
 return result;
}
