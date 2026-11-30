import type {EChartsOption} from 'echarts';
import type {ChartConfig,ChartKind,ChartPresentation,ChartReferenceLine} from '../../types';
import {axisDimensions,paddedAxisExtent,resolveAxisExtent,type AxisLimits,type PlotAxes} from '../analytics/analysisAxisLimits';

type Axis=Exclude<NonNullable<EChartsOption['xAxis']|EChartsOption['yAxis']>,unknown[]>;

export const barValueLabelKinds: ReadonlySet<ChartKind> = new Set(['bar', 'horizontal', 'stacked', 'grouped', 'percent_stacked']);
export const outsideBarValueLabelKinds: ReadonlySet<ChartKind> = new Set(['bar', 'horizontal', 'grouped']);

export function updateChartPresentation(config:ChartConfig,patch:ChartPresentation):ChartConfig {
 const presentation={...config.presentation,...patch};
 const hasSettings=Object.values(presentation).some(value=>value!=null&&value!==false);
 return {...config,presentation:hasSettings?presentation:undefined};
}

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

/** Convert original units to a coordinate ECharts can lay out on this axis. */
export function referenceCoordinate(axis:Axis,raw:number):number|undefined {
 const factor=(axis as Axis & {prismDataScale?:number}).prismDataScale??1;
 const coordinate=raw/factor;
 // The chart renderer normally rescales values outside this interval. A distant
 // annotation cannot change the scale of the original points after the query.
 if(!Number.isFinite(coordinate)||Math.abs(coordinate)>1e150||raw!==0&&Math.abs(coordinate)<1e-150)return;
 return coordinate;
}

export function outsideReferenceBounds(line:ChartReferenceLine,bounds?:AxisLimits){
 return bounds?.min!=null&&line.value<bounds.min||bounds?.max!=null&&line.value>bounds.max;
}

function withReferenceExtent<T extends Axis>(axis:T,coordinate:number):T{
 const a=axis as T & {dataMin?:number;dataMax?:number};
 return {
  ...axis,
  dataMin:Math.min(a.dataMin??coordinate,coordinate),
  dataMax:Math.max(a.dataMax??coordinate,coordinate),
  // Extreme scatter coordinates can already have automatic numeric bounds.
  ...(typeof axis.min==='number'?{min:Math.min(axis.min,coordinate)}:{}),
  ...(typeof axis.max==='number'?{max:Math.max(axis.max,coordinate)}:{}),
 };
}

function addReferenceLine(option:EChartsOption,kind:ChartKind|undefined,settings:ChartPresentation,id='prism-reference-line',displayValue?:string,seriesName='') {
 const line=settings.reference_line;
 if(!line||!measurementAxes(kind,option)[line.axis]||outsideReferenceBounds(line,settings.axis_limits?.[line.axis]))return;
 const axis=option[`${line.axis}Axis`];
 if(!axis||Array.isArray(axis))return;
 const value=referenceCoordinate(axis,line.value),series=option.series;
 if(value===undefined||!series)return;
 if(line.axis==='x'&&option.xAxis&&!Array.isArray(option.xAxis))option.xAxis=withReferenceExtent(option.xAxis,value);
 if(line.axis==='y'&&option.yAxis&&!Array.isArray(option.yAxis))option.yAxis=withReferenceExtent(option.yAxis,value);
 const name=[line.label?.trim(),displayValue??String(line.value)].filter(Boolean).join(' · ');
 // An annotation has no observations or selections of its own. Manual lines
 // remain independent; a derived average shares the measured legend name.
 option.series=[...(Array.isArray(series)?series:[series]),{
  id,name:seriesName,type:'scatter',silent:true,data:[],tooltip:{show:false},
  markLine:{
   silent:true,animation:false,symbol:['none','none'],lineStyle:{type:id==='prism-bar-average-line'?'dotted':'dashed',width:1.5},
   label:{show:true,position:id==='prism-bar-average-line'?'insideStartTop':'insideEndTop',formatter:()=>name,backgroundColor:'#fff',padding:[2,4],borderRadius:2},
   data:[line.axis==='x'?{xAxis:value}:{yAxis:value}],
  },
 }];
}

/** A mean of categories is meaningful only for a single categorical bar chart. */
export function supportsBarAverage(kind:ChartKind|undefined,option:EChartsOption):boolean {
 if(!['bar','horizontal'].includes(kind||'')||!option.grid||Array.isArray(option.grid))return false;
 const category=kind==='horizontal'?option.yAxis:option.xAxis;
 const measure=kind==='horizontal'?option.xAxis:option.yAxis;
 return !!category&&!Array.isArray(category)&&category.type==='category'&&!!measure&&!Array.isArray(measure)
  &&measure.type==='value'&&measure.show!==false&&measure.axisLabel?.show!==false;
}

function addBarAverageLine(option:EChartsOption,kind:ChartKind|undefined,settings:ChartPresentation,label:string){
 if(!supportsBarAverage(kind,option)||!option.series)return;
 const series=Array.isArray(option.series)?option.series:[option.series];
 if(series.length!==1||series[0].type!=='bar'||series[0].stack||!Array.isArray(series[0].data))return;
 const axis=kind==='horizontal'?'x':'y';
 const measure=option[`${axis}Axis`] as Axis & {prismDataScale?:number};
 const factor=measure.prismDataScale??1;
 const values:number[]=[];
 for(const point of series[0].data){
  const item=point as {value?:unknown;valueEvidence?:{value?:unknown};sourceRow?:{value?:unknown}}|null;
  const coordinate=Array.isArray(point)?point:typeof point==='number'?point:item?.value;
  const plotted=Array.isArray(coordinate)?coordinate[kind==='horizontal'?0:1]:coordinate;
  if(typeof plotted!=='number'||!Number.isFinite(plotted))continue;
  const evidence=item?.valueEvidence??item?.sourceRow;
  const raw=evidence?evidence.value:plotted*factor;
  if(typeof raw==='number'&&Number.isFinite(raw))values.push(raw);
 }
 if(!values.length)return;
 // Normalize before summing so even near-MAX_VALUE bars have a finite mean.
 // Compensated summation preserves small terms when signed bars cancel.
 const scale=values.reduce((maximum,value)=>Math.max(maximum,Math.abs(value)),0);
 let sum=0,correction=0;
 for(const value of values){
  const normalized=scale?value/scale:0,next=sum+normalized;
  correction+=Math.abs(sum)>=Math.abs(normalized)?(sum-next)+normalized:(normalized-next)+sum;
  sum=next;
 }
 const value=Math.max(-1,Math.min(1,(sum+correction)/values.length))*scale;
 const displayValue=value!==0&&(Math.abs(value)>=1e9||Math.abs(value)<1e-4)?value.toExponential(4):String(Number(value.toPrecision(6)));
 addReferenceLine(option,kind,{...settings,reference_line:{axis,value,label}},'prism-bar-average-line',displayValue,String(series[0].name??''));
}

function scatterMeanLine(points:readonly unknown[]):[number,number][] {
 const means=new Map<number,{sum:number;correction:number;count:number;min:number;max:number}>();
 for(const point of points){
  const value=Array.isArray(point)?point:(point as {value?:unknown[]}|null)?.value;
  if(!Array.isArray(value))continue;
  const [x,y]=value;
  if(typeof x!=='number'||typeof y!=='number'||!Number.isFinite(x)||!Number.isFinite(y))continue;
  const mean=means.get(x);
  if(!mean){means.set(x,{sum:y,correction:0,count:1,min:y,max:y});continue;}
  // The plotted values already use the scatter axis scale. Compensate the sum
  // for cancellation, and keep roundoff inside the extent of the source points.
  const sum=mean.sum+y;
  mean.correction+=Math.abs(mean.sum)>=Math.abs(y)?(mean.sum-sum)+y:(y-sum)+mean.sum;
  mean.sum=sum;
  mean.count++;
  mean.min=Math.min(mean.min,y);
  mean.max=Math.max(mean.max,y);
 }
 if(means.size<2)return [];
 return [...means].sort(([a],[b])=>a-b).map(([x,{sum,correction,count,min,max}])=>[x,Math.min(max,Math.max(min,(sum+correction)/count))]);
}

function addScatterMeanLines(option:EChartsOption,label:string){
 const {xAxis,yAxis,series}=option;
 if(!xAxis||Array.isArray(xAxis)||!['time','value'].includes(xAxis.type||'')||!yAxis||Array.isArray(yAxis)
  ||!['time','value'].includes(yAxis.type||'')||yAxis.show===false||yAxis.axisLabel?.show===false||!series)return;
 const points=Array.isArray(series)?series:[series];
 const lines=points.flatMap((point,index)=>{
  if(point.type!=='scatter'||!Array.isArray(point.data))return [];
  const data=scatterMeanLine(point.data);
  if(!data.length)return [];
  // Share the series name so its existing legend item toggles points and line.
  return [{id:`prism-scatter-mean-${index}`,type:'line' as const,name:point.name,encode:{x:0,y:1},
   silent:true,showSymbol:false,tooltip:{show:false},emphasis:{disabled:true},z:1,
   lineStyle:{type:'dashed' as const,width:2},data}];
 });
 if(!lines.length)return;
 option.series=[...points,...lines];
 const graphics=option.graphic?(Array.isArray(option.graphic)?option.graphic:[option.graphic]):[];
 option.graphic=[...graphics,{id:'scatter-mean-note',type:'text',right:12,top:graphics.some(item=>item.id==='point-sample')?17:4,
  silent:true,style:{text:label,fill:'#535b67',fontSize:11}}];
 const aria=option.aria,labelOptions=aria?.label,general=labelOptions?.general;
 option.aria={...aria,label:{...labelOptions,general:{...general,withoutTitle:`${general?.withoutTitle||''}${label}. `}}};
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

export function applyChartPresentation(option:EChartsOption,settings:ChartPresentation,kind?:ChartKind,scatterMeanLabel='Mean Y by X (displayed points)',barAverageLabel='Average (displayed bars)'):EChartsOption {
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
 if(settings.show_bar_values&&kind&&barValueLabelKinds.has(kind)&&result.series){
  const series=Array.isArray(result.series)?result.series:[result.series];
  // ECharts resolves outside to the signed end of each bar, including horizontal
  // and inverted axes. Stacked segments keep labels inside their own segment.
  const position=settings.bar_value_position==='outside'&&outsideBarValueLabelKinds.has(kind)?'outside':'inside';
  result.series=series.map(item=>item.type!=='bar'?item:{...item,label:{...item.label,show:true,position,
   formatter:(params:unknown)=>{
    const data=(params as {data?:{valueEvidence?:{value?:unknown};sourceRow?:{value?:unknown}}}).data;
    const row=data?.valueEvidence??data?.sourceRow;
    if(!row||typeof row.value!=='number'||!Number.isFinite(row.value))return '';
    // Display original units, even when the plotted coordinate was rescaled.
    const value=row.value;
    const text=value!==0&&(Math.abs(value)>=1e9||Math.abs(value)<1e-4)?value.toExponential(4):String(Number(value.toPrecision(6)));
    return kind==='percent_stacked'?text+'%':text;
   }},labelLayout:{hideOverlap:true}});
 }
 if(kind==='scatter'&&settings.scatter_line==='x_mean')addScatterMeanLines(result,scatterMeanLabel);
 if(settings.bar_average_line)addBarAverageLine(result,kind,settings,barAverageLabel);
 if(settings.reference_line)addReferenceLine(result,kind,settings);
 if(settings.axis_limits){
  const axes=measurementAxes(kind,result);
  const {x,y}=settings.axis_limits;
  const xAxis=result.xAxis,yAxis=result.yAxis;
  if(axes.x&&x&&xAxis&&!Array.isArray(xAxis))result.xAxis=withLimits(xAxis,x,kind==='horizontal');
  if(axes.y&&y&&yAxis&&!Array.isArray(yAxis))result.yAxis=withLimits(yAxis,y,['bar','stacked','grouped','area','stacked_area'].includes(kind||''));
 }
 return result;
}
