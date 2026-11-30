import {forestOption} from './forestOptions';
import {diagnosticOption} from './diagnosticOptions';
import {missingnessOption} from './missingnessOptions';
import {networkOption} from './networkOptions';
import {coordinateDomain,coordinateDomainBy,aggregateXDomain} from './coordinateScale';
import { extendedOptions,escapeTooltip } from './extendedOptions';
/** Pure option construction: no React, DOM, runtime renderer or locale state. */
import type { EChartsOption, CustomSeriesRenderItem } from 'echarts';
import type { ChartConfig, ChartResult } from '../../types';

const compactAxisFormat=new Intl.NumberFormat('en',{notation:'compact',maximumFractionDigits:2});
const measuredFormats={standard:new Intl.NumberFormat('en',{maximumSignificantDigits:6}),scientific:new Intl.NumberFormat('en',{maximumSignificantDigits:6,notation:'scientific'})};
const measurementFormat=(value:number)=>Number.isFinite(value)?measuredFormats[Math.abs(value)>=1e9||Math.abs(value)>0&&Math.abs(value)<1e-5?'scientific':'standard'].format(value):'';

export type ChartLabels = {unavailable?:string;translate?:(value:string)=>string;sourceRows?:string;contributingRows?:string;numericOverflow?:string;numericUnderflow?:string;displayedGroups?:string;bandwidth?:string;displayedOutliers?:string;offsetScaled?:string;binnedDensity?:string;approximateQuantiles?:string;numericUnavailable?:string;survivalProbability?:string;atRisk?:string;events?:string;censored?:string;censorMarks?:string;strip?:string;suppliedEstimate?:string;suppliedLower?:string;suppliedUpper?:string;referenceAnnotation?:string;reportedIntervals?:string;quartileEvaluation?:string;referenceEquality?:string;diagnosticObserved?:string;prevalence?:string;positiveClass?:string;binCount?:string;residualDefinition?:string;actual?:string;fitted?:string;missingNull?:string;observed?:string;nullPolicy?:string;informational?:string;patternRows?:string;coMissing?:string;pairObserved?:string;pairComplete?:string;patternsShown?:string;omittedRows?:string;pacf?:string;pacfEstimator?:string;pacfUnavailable?:string;lagUnavailable?:string;normalQuantile?:string;observedQuantile?:string;quartileReference?:string;hazen?:string;qqThinned?:string;qqExact?:string;rankLabel?:string;nativeTies?:string;membershipStrength?:string;densityAllocation?:string;noise?:string;additionalClusters?:string; size: string; outliers: string; nodeCount?:string;edgeCount?:string;edgeWeight?:string;nodeInfo?:string;layoutInfo?:string;nodeType?:string;outgoing?:string;incoming?:string;edgeInteraction?:string;matchingRows?:string;taskViewport?:string;clusterProjection?:string;tasks?:string;startTime?:string;endTime?:string;duration?:string;nativeStart?:string;nativeEnd?:string;resource?:string;milestone?:string;collapsed?:string;tupleSelection?:string;whiteNoiseShort?:string;seriesLatest?:string;acf?:string;lag?:string;whiteNoise?:string;priorityHigh?:string;priorityLow?:string;rank?:string;rankValue?:string;ties?:string;participants?:string;periodSelection?:string;precision?:string;mean?:string;overflow?:string;complete?:string;excluded?:string;categorySelection?:string;area?:string;count?:string;totalShare?:string;rowShare?:string;columnShare?:string;latest?:string;open?:string;close?:string;low?:string;high?:string;up?:string;down?:string;flat?:string;membership?:string;entropy?:string;allocation?:string;bias?:string;lowerAgreement?:string;upperAgreement?:string;pairMean?:string;difference?:string;agreement?:string;pairSelection?:string };

const palette = ['#6c5ce7', '#38b9a0', '#f2ad58', '#68a6f1', '#e67b9e', '#8b9aaf', '#9b79d2'];
/** Black/white foreground for the chart's opaque sRGB hex fills. */
export function solidTextColor(fill:string):'#000000'|'#ffffff' {
 const match=fill.match(/^#([0-9a-f]{3}|[0-9a-f]{6})$/i);
 if(!match)return '#000000';
 const hex=match[1].length===3?[...match[1]].map(value=>value+value).join(''):match[1];
 const linear=(value:number)=>{const channel=value/255;return channel<=.04045?channel/12.92:((channel+.055)/1.055)**2.4;};
 const luminance=.2126*linear(parseInt(hex.slice(0,2),16))+.7152*linear(parseInt(hex.slice(2,4),16))+.0722*linear(parseInt(hex.slice(4,6),16));
 return 1.05/(luminance+.05)>=(luminance+.05)/.05?'#ffffff':'#000000';
}
const candleTimeFormats=new Map<string,Intl.DateTimeFormat>();
/** Preserve UTC epoch coordinates while formatting the server-selected IANA display zone. */
export function candleTime(value:number,zone='UTC',compact=false):string {
 let formatter=candleTimeFormats.get(zone);
 if(!formatter){
  formatter=new Intl.DateTimeFormat('en-CA',{timeZone:zone,year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',second:'2-digit',hourCycle:'h23',timeZoneName:'shortOffset'});
  if(candleTimeFormats.size>=32)candleTimeFormats.delete(candleTimeFormats.keys().next().value!);
  candleTimeFormats.set(zone,formatter);
 }
 const parts=formatter.formatToParts(Math.floor(value));
 const part=(name:string)=>parts.find(item=>item.type===name)?.value||'';
 const date=`${part('year')}-${part('month')}-${part('day')}`,clock=`${part('hour')}:${part('minute')}:${part('second')}`;
 const remainder=((value%1000)+1000)%1000,micros=Math.floor(remainder*1000).toString().padStart(6,'0'),fraction=Number.isInteger(value)?micros.slice(0,3):micros;
 if(compact)return date+(clock==='00:00:00'&&remainder===0?'':`\n${clock}${remainder?`.${fraction}`:''}`);
 return `${date} ${clock}.${fraction} ${part('timeZoneName')}`;
}
type Datum = { label: string; value: number | null; x: number; y: number; size: number; group: string; values: number[]; outliers: number[];max_responsibility?:number;entropy?:number };
type ScatterDatum = {
  value: (number|null)[];
  linkedSelection?: NonNullable<ChartResult['selections']>[number];
  valueEvidence?: Datum;
  membershipRow?: Datum;
  standardizedRow?: Datum;
  rawCoordinateRow?: Datum;
};

/** Partition once while retaining original indices for linked selections and render callbacks.
 * Map insertion order preserves first-seen series order, including empty and missing groups. */
function indexedGroups<T,K>(rows:readonly T[],key:(row:T)=>K){
  const groups=new Map<K,{row:T;index:number}[]>();
  rows.forEach((row,index)=>{
    const value=key(row);
    const group=groups.get(value);
    if(group)group.push({row,index});
    else groups.set(value,[{row,index}]);
  });
  return groups;
}

/** The configured cap alone does not prove that any eligible points were omitted. */
export function hasPointSample(payload:ChartResult):boolean {
  return payload.truncated===true && payload.point_mode==='sample' && (payload.kind==='scatter'||payload.kind==='bubble');
}

export function chartOption(config: Pick<ChartConfig, 'kind' | 'color' | 'x' | 'y'> & Partial<Pick<ChartConfig, 'size'|'secondary_y'|'lower'|'upper'|'group'|'sort_by'>>, payload: ChartResult, interactive = false, compact = false, labels: ChartLabels = { size: 'Size', outliers: 'Outliers' }): EChartsOption {
  const primary=config.color||palette[0],seriesColors=[primary,...palette.filter(color=>color!==primary)];
  if(payload.aggregation&&config.kind==='waterfall'){
    let running=0,low=0,high=0;let reason='';
    for(const row of payload.data as {value:number|null;value_status?:string}[]){
      if(row.value==null||!Number.isFinite(row.value)||['overflow','underflow'].includes(row.value_status||'')){reason=row.value_status==='underflow'?labels.numericUnderflow||'Below numerical precision':row.value_status==='overflow'||row.value!=null?labels.numericOverflow||'Exceeds numeric range':labels.unavailable||'Unavailable';break;}
      running+=row.value;low=Math.min(low,running);high=Math.max(high,running);
      if(!Number.isFinite(running)||!Number.isFinite(high-low)){reason=labels.numericOverflow||'Exceeds numeric range';break;}
    }
    if(reason)return {animation:false,aria:{enabled:true,label:{description:reason}},graphic:[{type:'text',left:'center',top:'middle',style:{text:reason,fill:'#7d8598',fontSize:13}}]};
  }
  let compositionFactor=1;
  if(payload.aggregation&&['pie','donut','funnel','treemap','radar'].includes(config.kind)){
    const rows=payload.data as {value:number|null;value_status?:string}[],invalid=rows.some(row=>['overflow','underflow'].includes(row.value_status||'')||row.value!=null&&!Number.isFinite(row.value)),total=rows.reduce((sum,row)=>sum+(row.value??0),0);
    if(invalid||!Number.isFinite(total)&&!['pie','donut'].includes(config.kind)){const text=rows.some(row=>row.value_status==='overflow'||row.value!=null&&!Number.isFinite(row.value))||!Number.isFinite(total)?labels.numericOverflow||'Exceeds numeric range':labels.numericUnderflow||'Below numerical precision';return {animation:false,aria:{enabled:true,label:{description:text}},graphic:[{type:'text',left:'center',top:'middle',style:{text,fill:'#7d8598',fontSize:13}}]};}
    if(!Number.isFinite(total))compositionFactor=Math.max(...rows.map(row=>Math.abs(row.value||0)));
  }
  if(Array.isArray(payload.censor_marks)){
    const rows=payload.data as {x:number;value:number;time_text:string;at_risk:number;events:number;censored:number}[],marks=payload.censor_marks;
    const curve=labels.survivalProbability||'Survival probability',censored=labels.censorMarks||'Censor marks';
    return {animation:false,aria:{enabled:true,label:{description:`${curve}. ${censored}. step=end`}},grid:{top:24,right:16,bottom:60,left:54},legend:{bottom:0,type:'scroll'},xAxis:{type:'value',min:0,name:payload.x_label,nameLocation:'middle',nameGap:22,nameTextStyle:{fontSize:10},axisLabel:{hideOverlap:true}},yAxis:{type:'value',min:0,max:1,name:curve,nameTextStyle:{fontSize:10}},
      tooltip:{trigger:'item',renderMode:'richText',confine:true,formatter:(event:unknown)=>{const item=(event as {data:{survivalRow?:typeof rows[number];censorRow?:typeof marks[number]}}).data,r=item.survivalRow||item.censorRow;return r?[`${payload.x_label}: ${r.time_text}`,`${curve}: ${'value' in r?r.value:r.y}`,`${labels.atRisk||'At risk'}: ${r.at_risk}`,`${labels.events||'Events'}: ${r.events}`,`${labels.censored||'Censored'}: ${'censored' in r?r.censored:r.count}`].join('\n'):'';}},
      series:[{type:'line',name:curve,step:'end',showSymbol:false,smooth:false,lineStyle:{color:primary,width:2},data:rows.map(r=>({value:[r.x,r.value],survivalRow:r}))},{type:'scatter',name:censored,symbol:'path://M-5,0 L5,0 M0,-5 L0,5',symbolSize:10,itemStyle:{color:primary},data:marks.map(r=>({value:[r.x,r.y],censorRow:r}))}],};
  }
  if(config.kind==='forest'&&payload.forest)return forestOption(payload,primary,{estimate:labels.suppliedEstimate||'Supplied estimate',lower:labels.suppliedLower||'Supplied lower bound',upper:labels.suppliedUpper||'Supplied upper bound',reference:labels.referenceAnnotation||'Reference annotation',supplied:labels.reportedIntervals||'Reported intervals, not fitted confidence intervals',matching:labels.matchingRows||'Matching original rows',precision:labels.precision||'Float64 precision warning',offsetScaled:labels.offsetScaled||'Offset and scaled coordinate'},compact);
  if(payload.diagnostic_key){const diagnostic=diagnosticOption(payload,compact,seriesColors,labels);if(diagnostic)return diagnostic;}
  if(config.kind==='missingness'&&payload.missingness)return missingnessOption(payload,labels,seriesColors);
  if(config.kind==='qq'&&payload.qq){
    const meta=payload.qq,rows=payload.data as {x:number;y:number|null;group_key:string;label:string;observed_text:string;observed_status:string;rank:number;group_n:number;tie_count:number}[],symbols=['circle','rect','triangle','diamond','roundRect','pin'];
    const groups=meta.groups.filter(group=>group.valid_rows>0),keys=groups.map(group=>group.group_key),factor=meta.y_coordinate_scale||1;
    const names=new Map(groups.map(group=>[group.group_key,group.label]));
    const observedName=(payload.diagnostic_key==='residual_qq'||meta.derived_residual)?(labels.residualDefinition||'Residual = actual − prediction'):(payload.y_label||config.y||labels.observedQuantile||'Observed quantile');
    const factorLabel=factor!==1?` (× ${factor.toExponential(5)})`:'';
    const qualifier=meta.thinned?labels.qqThinned||'Display-thinned quantiles':labels.qqExact||'Full finite quantiles',reference=payload.diagnostic_key==='residual_qq'||meta.derived_residual?(labels.quartileEvaluation||'Full-evaluation Q1/Q3 reference'):(labels.quartileReference||'Full-population Q1/Q3 reference');
    return {animation:false,color:seriesColors,aria:{enabled:true,label:{description:[qualifier,labels.hazen||'Hazen plotting positions',reference,`N=${meta.valid_rows}`,`${labels.excluded||'Excluded rows'}=${meta.excluded_rows}`,meta.projection_warning,`× ${factor}`].filter(Boolean).join('. ')}},grid:{top:compact?40:25,right:15,bottom:groups.length>1?76:58,left:70},legend:groups.length>1?{bottom:0,type:'scroll',data:groups.map(group=>group.label)}:undefined,
      xAxis:{type:'value',name:`${labels.normalQuantile||'Theoretical standard-normal quantile'}\n${labels.hazen||'Hazen plotting positions'}`,nameLocation:'middle',nameGap:25,nameTextStyle:{fontSize:10},axisLabel:{hideOverlap:true}},
      yAxis:{type:'value',scale:true,name:`${observedName}${factorLabel}\n${qualifier}`,nameTextStyle:{fontSize:10},axisLabel:{formatter:(value:number)=>Number(value.toPrecision(6)).toString(),hideOverlap:true}},
      tooltip:{trigger:'item',renderMode:'richText',confine:true,formatter:(event:unknown)=>{const item=(event as {data:{qqRow?:typeof rows[number]}}).data,row=item.qqRow;return row?[names.get(row.group_key),`${observedName}: ${row.observed_text}`,`${labels.normalQuantile||'Theoretical standard-normal quantile'}: ${Number(row.x.toPrecision(7))}`,`${labels.rankLabel||'Full finite rank'}: ${row.rank}/${row.group_n}`,payload.diagnostic_key||meta.derived_residual?null:`${labels.nativeTies||'Matching native ties'}: ${row.tie_count}`,qualifier,reference,`× ${factor}`,meta.projection_warning].filter(Boolean).join('\n'):reference;}},
      series:[...groups.map((group,index)=>({type:'scatter' as const,name:group.label,symbol:symbols[index%symbols.length],symbolSize:7,itemStyle:{color:seriesColors[index%seriesColors.length],opacity:.75},data:rows.flatMap((row,i)=>row.group_key===group.group_key?[{value:[row.x,row.y],qqRow:row,linkedSelection:payload.selections?.[i]}]:[])})),...meta.reference_segments.map(line=>({type:'line' as const,name:`${names.get(line.group_key)} · ${reference}`,silent:true,showSymbol:false,lineStyle:{type:'dashed' as const,width:1.5,color:seriesColors[Math.max(0,keys.indexOf(line.group_key))%seriesColors.length]},data:[[line.x0,line.y0],[line.x1,line.y1]]}))],
    };
  }
  if((payload.data as {membership_strength?:number}[]).some(row=>typeof row.membership_strength==='number')){
    const rows=payload.data as {x:number;y:number;group:string;membership_strength:number}[],groups=[...new Set(rows.map(row=>row.group))],clusters=groups.filter(group=>group!=='Noise').sort((a,b)=>Number(a.replace(/\D/g,''))-Number(b.replace(/\D/g,''))),shown=clusters.slice(0,20),additional=labels.additionalClusters||'Additional clusters (point identities preserved)',noise=labels.noise||'Noise';
    const bucket=(group:string)=>group==='Noise'?noise:shown.includes(group)?group:additional,display=[...new Set(groups.map(bucket))],one=payload.projection_features?.length===1;
    return {animation:false,color:seriesColors,aria:{enabled:true,label:{description:labels.densityAllocation||'Density membership strength is not calibrated confidence. Noise is retained.'}},grid:compact?{top:20,right:12,bottom:55,left:46}:{top:30,right:20,bottom:65,left:65},legend:{bottom:0,type:'scroll'},xAxis:{type:'value',scale:true,name:payload.x_label,nameLocation:'middle',nameGap:18,nameTextStyle:{fontSize:10}},yAxis:one?{type:'value',min:-1,max:1,axisLabel:{show:false},axisLine:{show:false},axisTick:{show:false},splitLine:{show:false}}:{type:'value',scale:true,name:payload.y_label,nameTextStyle:{fontSize:10}},
      tooltip:{trigger:'item',renderMode:'richText',confine:true,formatter:(event:unknown)=>{const row=(event as {data:{densityRow:typeof rows[number]}}).data.densityRow;return [row.group==='Noise'?noise:row.group,`${payload.x_label}: ${Number(row.x.toPrecision(7))}`,...(one?[]:[`${payload.y_label}: ${Number(row.y.toPrecision(7))}`]),`${labels.membershipStrength||'Membership strength'}: ${Number(row.membership_strength.toPrecision(5))}`,labels.densityAllocation||'Density membership strength is not calibrated confidence. Noise is retained.'].join('\n');}},
      series:display.map((group,index)=>({type:'scatter' as const,name:group,symbol:group===noise?'path://M-4,-1L-1,-1L-1,-4L1,-4L1,-1L4,-1L4,1L1,1L1,4L-1,4L-1,1L-4,1Z':group===additional?'diamond':['circle','rect','triangle'][index%3],symbolSize:group===noise?8:6,itemStyle:{color:group===noise?'#8b9aaf':seriesColors[index%seriesColors.length],opacity:.78},data:rows.filter(row=>bucket(row.group)===group).map(row=>({value:[row.x,row.y],densityRow:row}))})),
    };
  }
  if(config.kind==='network')return networkOption(payload,labels,seriesColors,solidTextColor);
  if(config.kind==='gantt'){
    const rows=payload.data as {start:number;end:number;lane:number;label:string;resource:string|null;start_native:string;end_native:string;duration_text:string;matching_tuple_rows?:number;milestone:boolean;coordinate_collapsed:boolean}[],meta=payload.gantt,zone=meta?.time_zone||payload.time_zone||'UTC';
    const resourceRows=indexedGroups(rows,row=>row.resource),resources=[...resourceRows.keys()];
    const resourceColors=new Map(resources.map((resource,index)=>[resource,seriesColors[index%seriesColors.length]]));
    const low=rows.length?Math.min(...rows.map(row=>row.start)):0,high=rows.length?Math.max(...rows.map(row=>row.end)):1,padding=high===low?1:(high-low)*.02;
    const grouped=meta?.resource_column&&resources.length<=20?resources:[null],split=!!meta?.resource_column&&resources.length<=20;
    const render:CustomSeriesRenderItem=(params,api)=>{
      const row=rows[Number(api.value(3))],a=api.coord([row.start,row.lane]),b=api.coord([row.end,row.lane]),height=Math.max(3,Math.min(18,Math.abs((api.size!([0,1]) as number[])[1])*.65)),fill=meta?.resource_column?resourceColors.get(row.resource)!:primary;
      const system=params.coordSys as unknown as {x:number;width:number;y:number;height:number};if(a[1]<system.y-12||a[1]>system.y+system.height+12)return;
      const marker=row.milestone||row.coordinate_collapsed;
      const left=Number.isFinite(system.x)?system.x:-Infinity,right=Number.isFinite(system.width)?left+system.width:Infinity;if(marker&&(a[0]<left||a[0]>right)||!marker&&(b[0]<left||a[0]>right))return;
      return marker?{type:'polygon',shape:{points:row.milestone?[[a[0],a[1]-5],[a[0]+5,a[1]],[a[0],a[1]+5],[a[0]-5,a[1]]]:[[a[0],a[1]-5],[a[0]+5,a[1]+5],[a[0]-5,a[1]+5]]},style:{fill,stroke:solidTextColor(fill)==='#000000'?'#32354d':fill,lineWidth:1.2}}:{type:'rect',shape:{x:Math.max(left,a[0]),y:a[1]-height/2,width:Math.max(1,Math.min(right,b[0])-Math.max(left,a[0])),height},style:{fill,stroke:solidTextColor(fill)==='#000000'?'#32354d':fill}};
    };
    return {animation:false,color:seriesColors,aria:{enabled:true,label:{description:[`${labels.tasks||'Tasks'}: ${rows.length}`,labels.tupleSelection||'Click selects all identical native task/start/end/resource tuples.',meta?.collapsed_count?labels.collapsed||'Collapsed positive intervals':null].filter(Boolean).join('. ')}},
      grid:{top:30,left:100,right:rows.length>20?32:15,bottom:meta?.resource_column?90:70},
      xAxis:{type:'time',min:low-padding,max:high+padding,name:[`${payload.x_label||'Time'} (${zone})`,meta?.collapsed_count?labels.collapsed||'Collapsed positive intervals':null].filter(Boolean).join('\n'),nameLocation:'middle',nameGap:26,nameTextStyle:{fontSize:10},axisLabel:{hideOverlap:true,formatter:(value:number)=>candleTime(value,zone,true)}},
      yAxis:{type:'category',inverse:true,name:`${rows.length>20?labels.taskViewport||'Task lanes (viewport)':labels.tasks||'Tasks'} · ${rows.length}`,nameLocation:'start',data:rows.map((row,index)=>`${index+1} · ${row.label}`),axisLabel:{width:90,overflow:'truncate',fontSize:10,hideOverlap:true},axisTick:{show:false}},
      dataZoom:[{id:'gantt-time-inside',type:'inside' as const,xAxisIndex:0,filterMode:'weakFilter' as const},{id:'gantt-time-slider',type:'slider' as const,xAxisIndex:0,filterMode:'weakFilter' as const,bottom:split?25:5,height:14,showDetail:false},...(rows.length>20?[{type:'inside' as const,yAxisIndex:0,filterMode:'weakFilter' as const,startValue:0,endValue:19},{type:'slider' as const,orient:'vertical' as const,yAxisIndex:0,filterMode:'weakFilter' as const,startValue:0,endValue:19,right:0,width:12,showDetail:false}]:[])],
      ...(split?{legend:{type:'scroll' as const,bottom:0,data:resources.map(resource=>JSON.stringify(resource))}}:{}),
      tooltip:{trigger:'item',renderMode:'richText',confine:true,formatter:(event:unknown)=>{const row=(event as {data:{ganttRow:typeof rows[number]}}).data.ganttRow;return [JSON.stringify(row.label),`${labels.startTime||'Start time'}: ${candleTime(row.start,zone)}`,`${labels.endTime||'End time'}: ${candleTime(row.end,zone)}`,`${labels.nativeStart||'Native start (UTC)'}: ${row.start_native}`,`${labels.nativeEnd||'Native end (UTC)'}: ${row.end_native}`,`${labels.duration||'Duration'}: ${row.duration_text}`,meta?.resource_column?`${labels.resource||'Resource'}: ${JSON.stringify(row.resource)}`:null,row.milestone?labels.milestone||'Milestone':row.coordinate_collapsed?labels.collapsed||'Collapsed positive intervals':null,row.matching_tuple_rows?`${labels.matchingRows||'Matching original rows'}: ${row.matching_tuple_rows}`:null,labels.tupleSelection||'Click selects all identical native task/start/end/resource tuples.'].filter(Boolean).join('\n');}},
      series:grouped.map(resource=>({type:'custom' as const,name:split?JSON.stringify(resource):labels.tasks||'Tasks',renderItem:render,encode:{x:[1,2],y:0},data:(split?resourceRows.get(resource)!:rows.map((row,index)=>({row,index}))).map(({row,index})=>({value:[row.lane,row.start,row.end,index],ganttRow:row,linkedSelection:payload.selections?.[index]}))})),
    };
  }
  if(config.kind==='acf'||config.kind==='pacf'){
    const partial=config.kind==='pacf',rows=payload.data as {x:number;lag:number;value:number|null;status?:string}[],meta=partial?payload.pacf:payload.acf,cohort=meta?.cohort,band=meta?.reference_band,available=rows.some(row=>typeof row.value==='number'&&Number.isFinite(row.value)),unavailable=rows.filter(row=>row.value==null).length;
    const title=partial?(labels.pacf||'Partial autocorrelation'):(labels.acf||'Autocorrelation'),lag=labels.lag||'Lag (observation intervals)',assumption=labels.whiteNoise||'Approximate white-noise pointwise band; not simultaneous';
    return {animation:false,...(!available?{graphic:{type:'text' as const,left:'center',top:'middle',style:{text:labels.pacfUnavailable||'Partial autocorrelation unavailable',fill:'#8b9aaf',fontSize:12}}}:{}),aria:{enabled:true,label:{description:[title,partial?labels.pacfEstimator||'Biased Yule–Walker / Durbin–Levinson':null,unavailable?labels.lagUnavailable||'Numerically unavailable lag':null,`N=${meta?.selected_rows??''}`,cohort?.cadence,assumption].filter(Boolean).join('. ')}},
      grid:{top:partial?40+(unavailable?12:0)+(meta?.projection_warning?12:0):45,right:15,bottom:55,left:45},xAxis:{type:'value',min:-.5,max:Math.max(meta?.effective_lags||0,1)+.5,minInterval:1,name:`${lag}${cohort?.cadence?` · ${cohort.cadence}`:''}`,nameLocation:'middle',nameGap:26,axisLabel:{hideOverlap:true,formatter:(value:number)=>Number.isInteger(value)?String(value):''}},
      yAxis:{type:'value',min:-1,max:1,name:[`${title} · N=${meta?.selected_rows??rows.length}${cohort?.scope_applied==='latest'?` · ${labels.seriesLatest||'latest'}`:''}`,labels.whiteNoiseShort||'White-noise reference (pointwise)',...(unavailable?[labels.lagUnavailable||'Numerically unavailable lag']:[]),...(meta?.projection_warning?[labels.precision||'Float64 precision warning']:[])].join('\n'),nameTextStyle:{align:'left',fontSize:10,lineHeight:12},splitNumber:4},
      tooltip:{trigger:'item',renderMode:'richText',confine:true,formatter:(event:unknown)=>{const row=(event as {data:{acfRow:typeof rows[number]}}).data.acfRow;if(!row)return `${assumption}\n${band?.lower} … ${band?.upper}`;return [`${lag}: ${row.lag}`,`${title}: ${row.value==null?labels.lagUnavailable||'Numerically unavailable lag':row.value}`,`N=${meta?.selected_rows??rows.length}`,cohort?.cadence,partial?labels.pacfEstimator||'Biased Yule–Walker / Durbin–Levinson':null,`${assumption}: ${band?.lower} … ${band?.upper}`,meta?.projection_warning].filter(Boolean).join('\n');}},
      series:[{type:'bar',barMaxWidth:12,itemStyle:{color:primary},data:rows.map(row=>({value:[row.lag,row.value],acfRow:row})),...(band&&available?{markLine:{symbol:['none','none'],silent:false,label:{show:false},lineStyle:{type:'dashed' as const},data:[{yAxis:band.lower,name:assumption},{yAxis:band.upper,name:assumption}]}}:{})}],
    };
  }
  if(payload.coordinate_space==='engineering-scaled component values'){
    const rows=payload.data as {x:number;label?:string;order_label?:string;group:string;value:number|null;raw_value?:number|null;value_text?:string;value_status?:string}[],groupRows=indexedGroups(rows,row=>row.group),groups=[...groupRows.keys()];
    return {animation:false,color:seriesColors,aria:{enabled:true},grid:{top:24,right:15,bottom:60,left:55},xAxis:{type:'value',min:rows.length?Math.min(...rows.map(row=>row.x)):0,max:rows.length?Math.max(...rows.map(row=>row.x)):1,name:payload.x_label,nameLocation:'middle',nameGap:18,axisLabel:{hideOverlap:true}},yAxis:{type:'value',scale:true,name:payload.y_label,nameTextStyle:{align:'left'},axisLabel:{formatter:(value:number)=>Number(value.toPrecision(6)).toString()}},legend:{type:'scroll',bottom:0},
      tooltip:{trigger:'item',renderMode:'richText',confine:true,formatter:(event:unknown)=>{const row=(event as {data:{componentRow:typeof rows[number]}}).data.componentRow;return [row.order_label??row.label??String(row.x),row.group,row.value_text??String(row.raw_value??'—'),row.value_status&&row.value_status!=='finite'?row.value_status:'',payload.units].filter(Boolean).join('\n');}},
      series:groups.map((group,index)=>({type:'line' as const,name:group,connectNulls:false,smooth:false,showSymbol:rows.length<200,symbol:['circle','rect','triangle'][index%3],lineStyle:{type:(['solid','dashed','dotted'] as const)[index%3]},data:groupRows.get(group)!.map(({row})=>({value:[row.x,row.value],componentRow:row}))})),
    };
  }
  if(config.kind==='bump'){
    const rows=payload.data as {x:number;original_x?:number;label:string;group:string;rank:number|null;value_text?:string;value_status?:string;count:number;excluded_rows:number;tie_count:number;participant_count:number;missing:boolean}[],meta=payload.bump,groupRows=indexedGroups(rows,row=>row.group),groups=[...groupRows.keys()],zone=payload.time_zone||'UTC';
    const rank=payload.y_label||labels.rank||'Rank (1 is best)',direction=meta?.rank_order==='low'?labels.priorityLow||'Lowest value first':labels.priorityHigh||'Highest value first';
    return {animation:false,color:seriesColors,aria:{enabled:true,label:{description:[rank,'competition ties 1, 1, 3',meta?.projection_warning].filter(Boolean).join('. ')}},grid:{top:40,right:20,bottom:75,left:55},
      xAxis:{type:payload.x_axis_type==='time'?'time':'value',name:(payload.x_label||config.x)+(payload.x_axis_type==='time'?` (${zone})`:''),nameLocation:'middle',nameGap:25,axisLabel:{hideOverlap:true,...(payload.x_axis_type==='time'?{formatter:(value:number)=>candleTime(value,zone,true)}:{})}},
      yAxis:{type:'value',inverse:true,min:1,max:Math.max(meta?.entity_count||groups.length,2),minInterval:1,name:`${rank}\n${direction}`,nameTextStyle:{align:'left'},axisLabel:{formatter:(value:number)=>Number.isInteger(value)?String(value):''}},legend:{type:'scroll',bottom:0},
      tooltip:{trigger:'item',renderMode:'richText',confine:true,formatter:(event:unknown)=>{const row=(event as {data:{bumpRow:typeof rows[number]}}).data.bumpRow;return [payload.x_axis_type==='time'?candleTime(row.x,zone):row.label,direction,JSON.stringify(row.group),`${labels.rank||'Rank'}: ${row.rank??'—'}`,`${labels.rankValue||'Aggregate value'}: ${row.value_text??'—'}${row.value_status&&row.value_status!=='finite'?` (${row.value_status})`:''}`,`${labels.count||'Count'}: ${row.count} · ${labels.excluded||'Excluded rows'}: ${row.excluded_rows}`,`${labels.ties||'Tied participants'}: ${row.tie_count} · ${labels.participants||'Participants'}: ${row.participant_count}`,labels.periodSelection||'Click selects all original period/entity rows.'].join('\n');}},
      series:groups.map((group,index)=>({type:'line' as const,name:JSON.stringify(group),connectNulls:false,smooth:false,showSymbol:true,symbol:['circle','rect','triangle','diamond'][index%4],symbolSize:6,lineStyle:{type:(['solid','dashed','dotted'] as const)[index%3]},data:groupRows.get(group)!.map(({row,index})=>({value:[row.x,row.rank],bumpRow:row,linkedSelection:payload.selections?.[index]}))})),
      ...(interactive&&payload.x_axis_type==='time'?{brush:{xAxisIndex:0,brushMode:'single' as const,removeOnClick:false}}:{}),
    };
  }
  if(config.kind==='bland_altman') {
    const rows=payload.data as {x:number;y:number;a:number;b:number;mean:number|null;difference:number|null;mean_text?:string;difference_text?:string;mean_status?:string;difference_status?:string}[],agreement=payload.agreement;
    const xs=rows.map(row=>row.x),ys=[...rows.map(row=>row.y),agreement?.bias_coordinate,agreement?.lower_coordinate,agreement?.upper_coordinate].filter((value):value is number=>typeof value==='number'&&Number.isFinite(value));
    const bounds=(values:number[])=>{const min=values.length?Math.min(...values):0,max=values.length?Math.max(...values):1;return {min:min===max?min-.1:min,max:min===max?max+.1:max};};
    const xScale=agreement?.x_coordinate_scale||1,yScale=agreement?.y_coordinate_scale||1;
    const references=[{name:labels.bias||'Bias',value:agreement?.bias_coordinate,text:agreement?.bias_text??String(agreement?.bias??''),solid:true},{name:labels.lowerAgreement||'Lower agreement limit',value:agreement?.lower_coordinate,text:agreement?.lower_text??String(agreement?.lower??'')},{name:labels.upperAgreement||'Upper agreement limit',value:agreement?.upper_coordinate,text:agreement?.upper_text??String(agreement?.upper??'')}];
    return {animation:false,aria:{enabled:true,label:{description:[payload.x_label,payload.y_label,labels.agreement||'Classical 95% agreement limits',agreement?.projection_warning].filter(Boolean).join('. ')}},
      grid:{left:85,right:35,top:45,bottom:65},xAxis:{type:'value',...bounds(xs),name:payload.x_label||`${labels.pairMean||'Mean of A and B'}${xScale!==1?` (× ${xScale.toExponential()})`:''}`,nameLocation:'middle',nameGap:30,axisLabel:{hideOverlap:true,formatter:(value:number)=>Number(value.toPrecision(6)).toString()}},yAxis:{type:'value',...bounds(ys),name:payload.y_label||`${labels.difference||'Difference B − A'}${yScale!==1?` (× ${yScale.toExponential()})`:''}`,nameTextStyle:{align:'left'},nameGap:18,axisLabel:{formatter:(value:number)=>Number(value.toPrecision(6)).toString()}},
      tooltip:{trigger:'item',renderMode:'richText',confine:true,formatter:(params:unknown)=>{const event=params as {data?:{agreementRow?:typeof rows[number]};name?:string},row=event.data?.agreementRow;if(!row){const ref=references.find(item=>item.name===event.name);return ref?`${ref.name}: ${ref.text}`:String(event.name||'');}return [`A · ${config.x}: ${row.a}`,`B · ${config.y}: ${row.b}`,`${labels.pairMean||'Mean of A and B'}: ${row.mean_text??row.mean??'—'}`,`${labels.difference||'Difference B − A'}: ${row.difference_text??row.difference??'—'}`,labels.pairSelection||'Click selects all matching original A and B pairs.',agreement?.projection_warning].filter(Boolean).join('\n');}},
      series:[{type:'scatter',name:labels.agreement||'Classical 95% agreement limits',symbolSize:7,itemStyle:{color:primary,opacity:.7},data:rows.map((row,i)=>({value:[row.x,row.y],agreementRow:row,linkedSelection:payload.selections?.[i]})),markLine:{symbol:['none','none'],silent:false,label:{formatter:'{b}',position:'insideStartTop'},data:references.filter(item=>Number.isFinite(item.value)).map(item=>({name:item.name,yAxis:item.value,lineStyle:{color:primary,type:item.solid?'solid' as const:'dashed' as const}}))}}],
    };
  }
  if(config.kind==='candlestick') {
    const rows=payload.data as {x:number;label:string;open:number;close:number;low:number;high:number;direction:string}[];
    const prices=rows.flatMap(row=>[row.low,row.high]),magnitude=Math.max(...prices.map(Math.abs),0),factor=magnitude>1e150||magnitude>0&&magnitude<1e-150?magnitude:1;
    const low=prices.length?Math.min(...prices)/factor:0,high=prices.length?Math.max(...prices)/factor:1;
    const format=measurementFormat;
    const scope=payload.ohlc,zone=scope?.time_zone||payload.time_zone||'UTC',mode=scope&&scope.older_valid_rows>0?`${labels.latest||'Latest valid candles'}: ${scope.displayed_rows}/${scope.valid_rows}`:'';
    const directionMarkers=rows.flatMap((row,i)=>row.direction!=='flat'&&row.open/factor===row.close/factor?[{value:[row.x,row.close/factor],ohlcRow:row,linkedSelection:payload.selections?.[i],symbolRotate:row.direction==='down'?180:0}]:[]);
    return {animation:false,useUTC:true,aria:{enabled:true,label:{description:[payload.x_label,'OHLC',mode,scope?.projection_warning].filter(Boolean).join('. ')}},
      grid:{top:mode?60:40,left:80,right:30,bottom:75},
      xAxis:{type:'time',name:`${payload.x_label||config.x} (${zone})`,nameLocation:'middle',nameGap:30,axisLabel:{hideOverlap:true,formatter:(value:number)=>candleTime(value,zone,true)}},
      yAxis:{type:'value',scale:true,min:low===high?low-.1:low,max:low===high?high+.1:high,name:['OHLC',mode,scope?.projection_warning?labels.precision||'Float64 precision warning':null].filter(Boolean).join('\n'),nameTextStyle:{align:'left'},nameGap:15,axisLabel:{formatter:(value:number)=>format(value*factor)}},
      dataZoom:[{type:'inside',xAxisIndex:0}],
      tooltip:{trigger:'item',renderMode:'richText',confine:true,formatter:(params:unknown)=>{const row=(params as {data:{ohlcRow:typeof rows[number]}}).data.ohlcRow;return [candleTime(row.x,zone),zone,`${labels.open||'Open'}: ${row.open}`,`${labels.close||'Close'}: ${row.close}`,`${labels.low||'Low'}: ${row.low}`,`${labels.high||'High'}: ${row.high}`,row.direction==='up'?labels.up||'Up':row.direction==='down'?labels.down||'Down':labels.flat||'Flat',mode,scope?.projection_warning].filter(Boolean).join('\n');}},
      series:[{type:'candlestick',name:'OHLC',dimensions:[payload.x_label||config.x,'open','close','low','high'],encode:{x:0,y:[1,2,3,4]},barMaxWidth:28,itemStyle:{color:'transparent',color0:primary,borderColor:primary,borderColor0:primary,borderColorDoji:primary,borderWidth:1.5},data:rows.map((row,i)=>({value:[row.x,row.open/factor,row.close/factor,row.low/factor,row.high/factor],ohlcRow:row,linkedSelection:payload.selections?.[i],itemStyle:{color:row.direction==='down'?primary:'transparent',color0:row.direction==='down'?primary:'transparent',borderColor:primary,borderColor0:primary,borderColorDoji:primary}}))},...(directionMarkers.length?[{type:'scatter' as const,symbol:'triangle',symbolSize:8,itemStyle:{color:primary},data:directionMarkers}]:[])],
      ...(interactive?{brush:{xAxisIndex:0,brushMode:'single' as const,removeOnClick:false}}:{}),
    };
  }
  if(config.kind==='mosaic') {
    const rows=payload.data as {label:string;group:string;x0:number;x1:number;y0:number;y1:number;count:number;row_total:number;column_total:number;joint_fraction:number;row_fraction:number;column_fraction:number;zero_area:boolean}[];
    const groupRows=indexedGroups(rows,row=>row.group),groups=[...groupRows.keys()],quoted=(value:string)=>JSON.stringify(value);
    const strips=[...new Map(rows.map(row=>[row.label,{label:row.label,x0:row.x0,x1:row.x1}])).values()];
    const colors=seriesColors;
    const stripLabels:CustomSeriesRenderItem=(_params,api)=>{const point=api.coord([api.value(0),0]);return {type:'text',style:{x:point[0],y:point[1]+7,text:quoted(strips[_params.dataIndex].label),align:'center',verticalAlign:'top',fontSize:11,width:90,overflow:'truncate' as const,fill:'#737b91'}};};
    return {animation:false,color:colors,aria:{enabled:true,label:{description:[payload.x_label,payload.y_label,labels.area||'Tile area = count / complete category rows',String(payload.mosaic?.valid_rows??'')].join('. ')}},
      grid:{left:35,right:20,top:20,bottom:95},legend:{type:'scroll',bottom:0,data:groups.map(quoted)},
      xAxis:{type:'value',min:0,max:1,name:payload.x_label,nameLocation:'middle',nameGap:35,axisLabel:{show:false},axisTick:{show:false},axisLine:{show:false},splitLine:{show:false}},
      yAxis:{type:'value',min:0,max:1,name:payload.y_label,nameLocation:'middle',nameGap:18,axisLabel:{show:false},axisTick:{show:false},axisLine:{show:false},splitLine:{show:false}},
      tooltip:{trigger:'item',renderMode:'richText',confine:true,formatter:(params:unknown)=>{const row=(params as {data:{mosaicRow:typeof rows[number]}}).data.mosaicRow;return [`${payload.x_label}: ${quoted(row.label)}`,`${payload.y_label}: ${quoted(row.group)}`,`${labels.count||'Count'}: ${row.count}`,`${labels.totalShare||'Total share'}: ${(row.joint_fraction*100).toFixed(2)}% (${row.count}/${payload.mosaic?.valid_rows})`,`${labels.rowShare||'Within first category'}: ${(row.row_fraction*100).toFixed(2)}% (${row.count}/${row.row_total})`,`${labels.columnShare||'Within second category'}: ${(row.column_fraction*100).toFixed(2)}% (${row.count}/${row.column_total})`].join('\n');}},
      series:[...groups.map((group,index)=>{
        const cells=groupRows.get(group)!.flatMap(({row,index})=>!row.zero_area?[{value:[row.x0,row.x1,row.y0,row.y1],mosaicRow:row,linkedSelection:payload.selections?.[index]}]:[]);
        const render:CustomSeriesRenderItem=(params,api)=>{const row=cells[params.dataIndex].mosaicRow,start=api.coord([api.value(0),api.value(2)]),end=api.coord([api.value(1),api.value(3)]),width=Math.abs(end[0]-start[0]),height=Math.abs(end[1]-start[1]);return {type:'group',children:[{type:'rect',shape:{x:Math.min(start[0],end[0]),y:Math.min(start[1],end[1]),width,height},style:{fill:colors[index%colors.length],stroke:'#ffffff',lineWidth:1}},...(width>75&&height>35?[{type:'text' as const,style:{x:(start[0]+end[0])/2,y:(start[1]+end[1])/2,text:`${quoted(group)}\n${row.count}`,align:'center' as const,verticalAlign:'middle' as const,fontSize:11,width:Math.max(1,width-10),overflow:'truncate' as const,fill:solidTextColor(colors[index%colors.length])}}]:[])]};};
        return {type:'custom' as const,name:quoted(group),renderItem:render,encode:{x:[0,1],y:[2,3]},data:cells};
      }),{type:'custom',silent:true,renderItem:stripLabels,clip:false,data:strips.map(row=>[(row.x0+row.x1)/2,0])}],
    };
  }
  if(config.kind==='dumbbell') {
    const rows=payload.data as {label:string;value:number;secondary:number;delta:number|null;delta_status?:string;count:number;excluded_rows:number}[];
    const values=rows.flatMap(row=>[row.value,row.secondary]);
    const magnitude=Math.max(...values.map(Math.abs),0);
    const factor=magnitude>1e150||magnitude>0&&magnitude<1e-150?magnitude:1;
    const coordinates=values.map(value=>value/factor),lo=coordinates.length?Math.min(...coordinates):0,hi=coordinates.length?Math.max(...coordinates):1;
    const formatted=measurementFormat;
    const a=`A · ${payload.y_label||config.y}`,b=`B · ${payload.secondary_label||config.secondary_y||'B'}`;
    const change=(row:typeof rows[number])=>row.delta_status==='overflow'?labels.overflow||'Difference exceeds numeric range':`${row.delta!=null&&row.delta>0?'+':''}${row.delta==null?'—':formatted(row.delta)}`;
    const makeItem=(row:typeof rows[number],i:number,value:number[])=>({value,comparisonRow:row,linkedSelection:payload.selections?.[i]});
    const segment:CustomSeriesRenderItem=(_params,api)=>{const start=api.coord([api.value(0),api.value(2)]),end=api.coord([api.value(1),api.value(2)]);return {type:'line',shape:{x1:start[0],y1:start[1],x2:end[0],y2:end[1]},style:{stroke:config.color||palette[0],lineWidth:2,opacity:.6}};};
    return {animation:false,color:seriesColors.slice(0,2),aria:{enabled:true,label:{description:[a,b,labels.mean||'Complete-pair means',payload.comparison?.projection_warning].filter(Boolean).join('. ')}},
      grid:{left:100,right:rows.length<=16?145:35,top:35,bottom:75,containLabel:false},legend:{type:'scroll',bottom:0,data:[a,b]},
      xAxis:{type:'value',scale:true,min:lo===hi?lo-.1:lo,max:lo===hi?hi+.1:hi,name:[labels.mean||'Complete-pair means',payload.comparison?.projection_warning?labels.precision||'Float64 precision warning':null].filter(Boolean).join(' · '),nameLocation:'middle',nameGap:30,axisLabel:{hideOverlap:true,formatter:(value:number)=>formatted(value*factor)}},
      yAxis:{type:'category',inverse:true,data:rows.map(row=>row.label),axisLabel:{width:85,overflow:'truncate'}},
      ...(rows.length>20?{dataZoom:[{type:'inside' as const,yAxisIndex:0,startValue:0,endValue:19},{type:'slider' as const,yAxisIndex:0,right:0,width:12,startValue:0,endValue:19}]}:{}),
      tooltip:{trigger:'item',renderMode:'richText',confine:true,formatter:(params:unknown)=>{const row=(params as {data:{comparisonRow:typeof rows[number]}}).data.comparisonRow;return [row.label,`${a}: ${row.value}`,`${b}: ${row.secondary}`,`Δ (B − A): ${change(row)}`,`${labels.complete||'Complete pairs'}: ${row.count}`,`${labels.excluded||'Excluded rows'}: ${row.excluded_rows}`,labels.categorySelection||'Click selects all category rows, including excluded measurements.',payload.comparison?.projection_warning].filter(Boolean).join('\n');}},
      series:[{type:'custom',renderItem:segment,encode:{x:[0,1],y:2},data:rows.map((row,i)=>makeItem(row,i,[row.value/factor,row.secondary/factor,i]))},
        ...([['circle',a,'value'],['rect',b,'secondary']] as const).map(([symbol,name,key])=>({type:'scatter' as const,name,symbol,symbolSize:9,data:rows.map((row,i)=>makeItem(row,i,[row[key]/factor,i])),label:{show:rows.length<=16,position:'right' as const,width:125,overflow:'break' as const,lineHeight:14,formatter:(params:unknown)=>{const row=(params as {data:{comparisonRow:typeof rows[number]}}).data.comparisonRow;return key==='secondary'?`Δ ${row.delta_status==='overflow'?'\n':''}${change(row)}`:'';}},labelLayout:{hideOverlap:true}}))],
      ...(interactive?{brush:{yAxisIndex:0,brushMode:'single' as const,removeOnClick:false}}:{}),
    };
  }
  if(config.kind==='ecdf') {
    const evidence=payload.distribution;
    const mode=payload.y_label || (evidence?.mode==='thinned'?'Cumulative proportion (display-thinned ECDF)':evidence?.approximate?'Cumulative proportion (binned approximation)':'Cumulative proportion (exact)');
    const rows=payload.data as {x:number;value:number;group?:string|null;count?:number;cumulative_count?:number;synthetic?:boolean;lower?:number;upper?:number;upper_inclusive?:boolean}[];
    const domain=coordinateDomain(rows.map(row=>row.x));
    const groupRows=indexedGroups(rows,row=>row.group),groups=[...groupRows.keys()];
    const rawGroupLabel=(group:string|null|undefined)=>evidence?.group_counts?.find(g=>g.group===group)?.label??String(group??'(missing)');
    const quoteGroupLabels=groups.some(group=>rawGroupLabel(group)==='');
    const groupLabel=(group:string|null|undefined)=>quoteGroupLabels?JSON.stringify(rawGroupLabel(group)):rawGroupLabel(group);
    const warning=evidence?.projection_warning;
    return {
      animation:false,color:seriesColors,aria:{enabled:true,label:{description:[`${payload.x_label||config.y}: ${domain.rawMin}–${domain.rawMax}`,mode,warning].filter(Boolean).join('. ')}},
      textStyle:{fontFamily:'Inter, Pretendard, system-ui, sans-serif',fontSize:compact?11:12},
      grid:{top:60,right:25,bottom:groups.length>1?85:55,left:65},
      xAxis:{type:'value',scale:true,min:domain.min,max:domain.max,name:[`${payload.x_label||config.y}${domain.factor!==1?` (× ${domain.factor.toExponential()})`:''}`,warning?labels.precision||'Float64 precision warning':null].filter(Boolean).join(' · '),nameLocation:'middle',nameGap:30,axisLabel:{hideOverlap:true}},
      yAxis:{type:'value',min:0,max:1,name:mode.replace(' (','\n('),nameTextStyle:{align:'left'},nameGap:18,axisLabel:{formatter:(value:number)=>`${Math.round(value*100)}%`}},
      ...(groups.length>1?{legend:{type:'scroll' as const,bottom:0}}:{}),
      tooltip:{trigger:'item',renderMode:'richText',confine:true,formatter:(params:unknown)=>{
        const row=(params as {data:{distributionRow:typeof rows[number]}}).data.distributionRow;
        const denominator=evidence?.group_counts?.find(g=>g.group===row.group)?.valid_rows??evidence?.valid_rows;
        return [mode,groupLabel(row.group),`${payload.x_label||config.y}: ${row.x}`,`${row.upper_inclusive===false?'<':'≤'} ${row.upper??row.x}`,`${row.cumulative_count??0} / ${denominator??''} (${(row.value*100).toFixed(2)}%)`,warning].filter(v=>v!=null&&v!=='').join('\n');
      }},
      series:groups.map((group,index)=>({type:'line' as const,name:groupLabel(group),step:'end' as const,smooth:false,showSymbol:rows.length<200,symbol:['circle','rect','triangle','diamond'][index%4],lineStyle:{type:(['solid','dashed','dotted'] as const)[index%3]},data:groupRows.get(group)!.map(({row,index})=>({value:[row.x/domain.factor,row.value],distributionRow:row,linkedSelection:row.synthetic?undefined:payload.selections?.[index]}))})),
      ...(interactive?{brush:{xAxisIndex:0,brushMode:'single' as const,removeOnClick:false}}:{}),
    };
  }
  if(payload.extended){const plotted=compositionFactor===1?payload:{...payload,data:(payload.data as Record<string,unknown>[]).map(row=>({...row,value:Number(row.value)/compositionFactor,raw_value:row.value,value_text:row.value_text??String(row.value)}))};return qualifyChart(extendedOptions(config,plotted,interactive,compact,labels.translate),payload,labels,compact);}
  config = { ...config, x: payload.x_label || config.x, y: payload.y_label || config.y };
  const data = payload.data as Datum[];
  const aggregateRows=Array.isArray(payload.aggregation?.groups)?payload.aggregation.groups as Record<string,unknown>[]:[];
  let valueFactor=['bar','line','area','horizontal','histogram','stacked'].includes(config.kind)&&!payload.coordinate_space&&!payload.distribution_summary?coordinateDomain(data.flatMap(row=>typeof row.value==='number'?[row.value]:[])).factor:1;
  const value=(raw:number|null|undefined)=>raw==null?raw:raw/valueFactor;
  const xProjection=aggregateXDomain(config.kind,payload),xFactor=xProjection?.factor||1;
  const xCoordinate=(raw:number|undefined)=>raw==null?raw:raw/xFactor;
  const axisType = payload.x_axis_type || (['scatter', 'bubble'].includes(config.kind) ? 'value' : 'category');
  const continuous = axisType !== 'category';
  const color = config.color || palette[0];
  const item = <T,>(value: T, index: number) => ({ value,valueEvidence:{...aggregateRows[index],...data[index]}, linkedSelection: payload.selections?.[index] });
  const option: EChartsOption = {
    animation: false, useUTC: true, color: [color, ...palette.filter(c => c !== color)],
    textStyle: { fontFamily: 'Inter, Pretendard, system-ui, sans-serif', color: '#7d8598', fontSize: 11 },
    tooltip: { trigger: 'axis', backgroundColor: '#fff', borderColor: '#e9eaf1', textStyle: { color: '#32354d' }, confine: true },
    grid: { top: 30, right: 30, bottom: 55, left: 75, containLabel: false },
    xAxis: continuous
      ? { type: axisType, scale: payload.x_axis_scale === true, name: axisType === 'time' ? `${config.x} (UTC)` : config.x, nameLocation: 'middle', nameGap: 30, axisLabel: { hideOverlap: true } }
      : { type: 'category', data: data.map(row => row.label), axisLine: { lineStyle: { color: '#e7eaf1' } }, axisTick: { show: false }, axisLabel: { hideOverlap: true, width: 90, overflow: 'truncate' } },
    yAxis: { type: 'value', splitLine: { lineStyle: { color: '#eff0f6', type: 'dashed' } }, axisLabel: { formatter: (value: number) => compactAxisFormat.format(value) } },
    aria: { enabled: true },
  };
  if (['bar', 'line', 'area', 'horizontal', 'histogram'].includes(config.kind)) {
    const horizontal = config.kind === 'horizontal';
    if (horizontal) { option.yAxis = { type: axisType, name: axisType === 'time' ? `${config.x} (UTC)` : undefined, ...(continuous ? {} : { data: data.map(row => row.label), inverse: config.sort_by === 'value' }), axisTick: { show: false }, axisLine: { lineStyle: { color: '#e7eaf1' } }, axisLabel: { width: 100, overflow: 'truncate' } }; option.xAxis = { type: 'value', splitLine: { lineStyle: { color: '#eff0f6' } } }; option.grid = { left: 120, right: 35, top: 20, bottom: 40 }; }
    option.series = [{ type: config.kind === 'line' || config.kind === 'area' ? 'line' : 'bar', name: config.y, data: data.map((row, index) => item(continuous ? (horizontal ? [value(row.value), xCoordinate(row.x)] : [xCoordinate(row.x), value(row.value)]) : value(row.value), index)), smooth: false, step: payload.step, symbolSize: 6, barMaxWidth: 56, itemStyle: { borderRadius: config.kind === 'histogram' ? 0 : [5, 5, 0, 0] }, ...(config.kind === 'area' ? { areaStyle: { opacity: .13 } } : {}) }];
  } else if (config.kind === 'stacked') {
    const labels = [...new Set(data.map(row => row.label))];
    const groups = [...new Set(data.map(row => row.group))];
    option.xAxis = { ...option.xAxis as object, data: labels };
    option.legend = { bottom: 0, type: 'scroll' };
    // Preserve the first matching row and original selection index without
    // rescanning all source rows for every group/category pair.
    const indexes = new Map<string, Map<string, number>>(),positions=new Map<string,number>();
    data.forEach((row, index) => {
      if(!positions.has(row.label))positions.set(row.label,row.x);
      if (!indexes.has(row.group)) indexes.set(row.group, new Map());
      const group = indexes.get(row.group)!;
      if (!group.has(row.label)) group.set(row.label, index);
    });
    option.series = groups.map(group => ({ type: 'bar', name: group, stack: 'total', barMaxWidth: 60, data: labels.map(label => { const index = indexes.get(group)?.get(label) ?? -1; const measure=index<0?0:value(data[index].value);return item(continuous?[xCoordinate(positions.get(label)),measure]:measure, index); }) }));
  } else if (config.kind === 'scatter' || config.kind === 'bubble') {
    option.grid = { top: 35, right: 30, bottom: 80, left: 75 };
    option.xAxis = { type: axisType, name: axisType === 'time' ? `${config.x} (UTC)` : config.x, nameLocation: 'middle', nameGap: 30, splitLine: { lineStyle: { color: '#f0f1f6' } } };
    option.yAxis = { type: 'value', name: config.y, splitLine: { lineStyle: { color: '#f0f1f6' } } };
    option.tooltip = { trigger: 'item', confine: true };
    option.legend = { bottom: 0, type: 'scroll', ...(payload.point_mode&&!config.group&&config.y
      ? {formatter:(name:string)=>name==='전체'?config.y:name} : {}) };
    if (hasPointSample(payload)) {
      const template=labels.translate?.('Sampled points: {0}')||'Sampled points: {0}';
      const sample=template.replace('{0}',String(data.length));
      option.graphic=[{id:'point-sample',type:'text',right:12,top:4,silent:true,
        style:{text:sample,fill:'#535b67',fontSize:11}}];
      option.aria={enabled:true,label:{general:{withoutTitle:sample+'. '}}};
    }
    if (interactive) option.brush = { xAxisIndex: 0, yAxisIndex: 0, brushMode: 'single', transformable: true, removeOnClick: false, brushStyle: { borderColor: color, color: `${color}18` }, outOfBrush: { colorAlpha: .2 } };
    // Only display coordinates are scaled; native click predicates remain server-owned.
    const standardized=payload.coordinate_space?.startsWith('standardized')===true;
    const standardizedStrip=standardized&&payload.projection_features?.length===1;
    const displayStrip=payload.projection?.y_display_only;
    const xDomain=!standardized&&axisType==='value'?coordinateDomainBy(data,row=>row.x):null;
    const yDomain=!standardized&&!displayStrip&&payload.y_axis_type!=='time'?coordinateDomainBy(data,row=>row.y):null;
    const xFactor=xDomain?.factor||1,yFactor=yDomain?.factor||1;
    if(xDomain&&xFactor!==1){
      const scaled={...option.xAxis,prismDataScale:xFactor,name:`${config.x} (× ${xFactor.toExponential(4)})`,min:xDomain.min,max:xDomain.max};
      option.xAxis=scaled;
    }
    if(yDomain&&yFactor!==1){
      const scaled={...option.yAxis,prismDataScale:yFactor,name:`${config.y} (× ${yFactor.toExponential(4)})`,min:yDomain.min,max:yDomain.max};
      option.yAxis=scaled;
    }
    const bubble=config.kind==='bubble';
    const scaled=xFactor!==1||yFactor!==1;
    const keepRaw=!standardized&&(scaled||displayStrip);
    const keepEvidence=payload.aggregation||payload.distribution_summary;
    let maximum=1,hasMembership=false;
    const grouped = new Map<string, ScatterDatum[]>();
    data.forEach((row, index) => {
      let points=grouped.get(row.group);
      if(!points){points=[];grouped.set(row.group,points);}
      const membership=typeof row.max_responsibility==='number';
      const value=standardized||membership
        ? [row.x,row.y,row.size]
        : [row.x == null ? null : row.x/xFactor,row.y == null ? null : row.y/yFactor,row.size];
      const point:ScatterDatum={value,linkedSelection:payload.selections?.[index]};
      if(bubble)maximum=Math.max(maximum,Math.abs(row.size||1));
      if(keepEvidence)point.valueEvidence={...aggregateRows[index],...row};
      if(membership){hasMembership=true;point.membershipRow=row;}
      else if(standardizedStrip)point.standardizedRow=row;
      else if(keepRaw)point.rawCoordinateRow=row;
      points.push(point);
    });
    if(standardizedStrip)option.yAxis={...option.yAxis as object,min:-1,max:1,name:undefined,axisLabel:{show:false},axisTick:{show:false},axisLine:{show:false},splitLine:{show:false}};
    if(standardizedStrip)option.tooltip={trigger:'item',renderMode:'richText',confine:true,formatter:(event:unknown)=>{const row=(event as {data:{standardizedRow:Datum}}).data.standardizedRow;return row?[row.group,`${config.x}: ${row.x}`,labels.clusterProjection||'Cluster IDs are arbitrary; this is a standardized fitted-feature projection.'].join('\n'):'';}};
    if(hasMembership){
      if(payload.projection_features?.length===1)option.yAxis={...option.yAxis as object,min:-1,max:1,name:undefined,axisLabel:{show:false},axisTick:{show:false},axisLine:{show:false},splitLine:{show:false}};
      option.tooltip={trigger:'item',renderMode:'richText',confine:true,formatter:(params:unknown)=>{const row=(params as {data:{membershipRow?:Datum}}).data.membershipRow;if(!row)return '';return [row.group,`${config.x}: ${row.x}`,...(payload.projection_features?.length===1?[]:[`${config.y}: ${row.y}`]),`${labels.membership||'Maximum model membership'}: ${((row.max_responsibility??0)*100).toFixed(2)}%`,`${labels.entropy||'Assignment entropy'}: ${(row.entropy??0).toFixed(3)}`,labels.allocation||'Fitted model allocation, not class confidence.'].join('\n');}};
    }
    if(!standardized&&scaled&&!displayStrip)option.tooltip={trigger:'item',renderMode:'richText',confine:true,formatter:(event:unknown)=>{const row=(event as {data:{rawCoordinateRow:Datum}}).data.rawCoordinateRow;return `${row.group}\n${config.x}: ${axisType==='time'?candleTime(row.x,payload.time_zone):row.x}\n${config.y}: ${payload.y_axis_type==='time'?candleTime(row.y,payload.y_time_zone):row.y}`;}};
    option.series = [...grouped].map(([group, points]) => ({ type: 'scatter', name: group, dimensions: [{ name: config.x || 'X', type: axisType === 'time' ? 'time' : 'float' }, { name: config.y || 'Y', type: 'float' }, { name: config.size || labels.size, type: 'float' }], encode: { x: 0, y: 1, tooltip: bubble ? [0, 1, 2] : [0, 1] }, data: points, symbolSize: bubble ? (value: number[]) => 8 + Math.sqrt(Math.abs(value[2] || 0) / maximum) * 34 : 8, itemStyle: { opacity: .72 } }));
  } else if (['pie', 'donut', 'funnel', 'treemap', 'radar'].includes(config.kind)) {
    delete option.xAxis; delete option.yAxis; delete option.grid;
    option.tooltip = { trigger: 'item', confine: true };
    const items = data.map((row, index) => ({ name: row.label, value: (row.value ?? 0)/compositionFactor,valueEvidence:{...aggregateRows[index],...row}, linkedSelection: payload.selections?.[index] }));
    if (config.kind === 'pie' || config.kind === 'donut') {
      option.legend = { bottom: 0, type: 'scroll', icon: 'circle' };
      option.series = [{ type: 'pie', radius: config.kind === 'donut' ? ['48%', '72%'] : '70%', center: ['50%', '45%'], itemStyle: { borderColor: '#fff', borderWidth: 4, borderRadius: 5 }, label: { show: data.length <= 20, formatter: '{b}\n{d}%', color: '#737b91' }, data: items }];
    } else if (config.kind === 'funnel') {
      option.series = [{ type: 'funnel', left: '15%', width: '70%', top: 20, bottom: 20, label: { position: 'inside', formatter: '{b}: {c}' }, data: items }];
    } else if (config.kind === 'treemap') {
      option.series = [{ type: 'treemap', roam: false, nodeClick: false, breadcrumb: { show: false }, label: { formatter: '{b}\n{c}' }, data: items }];
    } else {
      const top = items.slice(0, 20);
      const maximum = Math.max(...top.map(item => item.value), 1) * 1.2;
      option.radar = { indicator: top.map(item => ({ name: item.name, max: maximum })), radius: '64%', splitArea: { areaStyle: { color: ['#faf9ff', '#fff'] } } };
      option.series = [{ type: 'radar', data: [{ value: top.map(item => item.value), name: config.y }], areaStyle: { opacity: .16 } }];
    }
  } else if (config.kind === 'box') {
    option.series = [{ type: 'boxplot', data: data.map((row, index) => item(row.values, index)), itemStyle: { color: `${color}24`, borderColor: color } }, { type: 'scatter', name: labels.outliers, data: data.flatMap((row, i) => row.outliers.map((value,j) => ({ value: [i, value],valueEvidence:row,outlierText:(row as unknown as {outlier_texts?:string[]}).outlier_texts?.[j], linkedSelection: payload.distribution_summary?payload.selections?.[i]:payload.selections?.[i] ? { label: `${payload.selections[i].label} · ${config.y}=${value}`, conditions: [...payload.selections[i].conditions, { column: config.y, operator: 'range', lower: value, upper: value }] } : undefined }))), symbolSize: 5 }];
  } else if (config.kind === 'heatmap') {
    const labels = payload.labels || [];
    const xLabels=payload.x_labels||labels,yLabels=payload.y_labels||labels;
    option.xAxis = { type: 'category', name: payload.x_name||payload.x_label, data: xLabels, axisLabel: { rotate: 25, interval: 0 } };
    option.yAxis = { type: 'category', name: payload.y_name||payload.y_label, data: yLabels };
    option.grid = { top: 20, right: 25, bottom: 85, left: 100 };
    option.tooltip = { position: 'top', confine: true,renderMode:'richText',formatter:(params:unknown)=>{const [x,y,value,n]=(params as {value:number[]}).value;const coordinates=`${payload.y_name||payload.y_label||'Row'}: ${yLabels[y]}\n${payload.x_name||payload.x_label||'Column'}: ${xLabels[x]}`;return payload.correlation_matrix?`${coordinates}\nr: ${value==null?'—':Number(value).toFixed(3)}\nn: ${n??'—'}`:`${coordinates}\n${value}`;} };
    option.visualMap = { dimension: 2, min: payload.value_min ?? -1, max: payload.value_max ?? 1, calculable: true, orient: 'horizontal', bottom: 0, left: 'center', inRange: { color: payload.value_format==='count'?['#eff3ff','#6c5ce7','#281279']:['#38b9a0', '#f4f4fa', color] } };
    option.series = [{ type: 'heatmap', data: payload.data as number[][], label: { show: Math.max(xLabels.length,yLabels.length) <= 8, formatter: (params: unknown) => { const [,,v,n] = (params as { value: number[] }).value; return v == null ? '—' : payload.value_format === 'count' ? String(v) : `${v.toFixed(2)}${payload.correlation_matrix&&n!=null?`\nn=${n}`:''}`; } }, itemStyle: { borderColor: '#fff', borderWidth: 3 } }];
  } else if (config.kind === 'waterfall') {
    let total = 0;
    const base: number[] = [], values: number[] = [];
    for (const row of data) { const value = row.value ?? 0; base.push(value >= 0 ? total : total + value); values.push(Math.abs(value)); total += value; }
    // The original prefix guard above remains authoritative; scale only checked display coordinates.
    valueFactor=coordinateDomain([...base,...values,total]).factor;
    option.series = [{ type: 'bar', stack: 'total', silent: true, itemStyle: { color: 'transparent' }, data: base.map((v,i)=>continuous?[xCoordinate(data[i].x),v/valueFactor]:v/valueFactor) }, { type: 'bar', name: config.y, stack: 'total', data: values.map((v, i) => ({ ...item(continuous?[xCoordinate(data[i].x),v/valueFactor]:v/valueFactor,i), itemStyle: { color: (data[i].value ?? 0) < 0 ? '#e67b9e' : color } })), barMaxWidth: 55 }];
  }
  if((valueFactor!==1||xFactor!==1)&&!payload.aggregation)option.tooltip={trigger:'item',renderMode:'richText',confine:true,formatter:(event:unknown)=>{const row=(event as {data:{valueEvidence?:Datum}}).data?.valueEvidence;return row?[xFactor!==1?`${config.x}: ${row.label??row.x}`:row.label,row.group,`${config.y}: ${row.value??'—'}`].filter(v=>v!=null&&v!=='').join('\n'):'';}};
  if(payload.aggregation)option.tooltip={trigger:'item',renderMode:'richText',confine:true,formatter:(event:unknown)=>{const row=(event as {data:{valueEvidence?:Datum}}).data?.valueEvidence;return row?[row.label,row.group,`${payload.y_label||config.y}: ${String((row as unknown as Record<string,unknown>).value_text??row.value??'—')}`,String((row as unknown as Record<string,unknown>).value_status||''),`${labels.contributingRows||'Contributing rows'}: ${String((row as unknown as Record<string,unknown>).contributing_count??'—')}`,`${labels.sourceRows||'Source rows'}: ${String((row as unknown as Record<string,unknown>).source_count??'—')}`,`${labels.excluded||'Excluded rows'}: ${String((row as unknown as Record<string,unknown>).excluded_count??'—')}`].filter(Boolean).join('\n'):'';}};
  if(config.kind==='waterfall'&&(valueFactor!==1||xFactor!==1)&&option.tooltip&&!Array.isArray(option.tooltip)){
    const tooltip=option.tooltip,formatter=tooltip.formatter as (event:unknown)=>string;
    option.tooltip={...tooltip,renderMode:'html',enterable:false,padding:4,extraCssText:'pointer-events:none;max-width:calc(100% - 16px);white-space:normal;overflow-wrap:anywhere;',formatter:(event:unknown)=>formatter(event).split('\n').map(escapeTooltip).join('<br/>')};
  }
  if(payload.projection?.y_display_only){option.yAxis={type:'value',min:-1,max:1,show:false};option.tooltip={trigger:'item',renderMode:'richText',confine:true,formatter:(event:unknown)=>{const point=(event as {data:{value:number[];rawCoordinateRow?:Datum};seriesName?:string}).data,value=point.value;return `${(event as {seriesName?:string}).seriesName||''}\n${payload.x_label||config.x}: ${point.rawCoordinateRow?.x??value[0]}\n${labels.strip||'Display strip (not a measured variable)'}`;}};}
  if (compact) {
    option.textStyle = { ...option.textStyle, fontSize: 12 };
    if (['bar', 'line', 'area', 'histogram'].includes(config.kind)) {
      option.grid = { top: 18, right: 24, bottom: 30, left: 60 };
      option.yAxis = { ...option.yAxis as object, splitNumber: 3 };
    }
    if(config.kind==='heatmap'){
      option.grid={top:24,right:46,bottom:55,left:68};
      option.xAxis={...option.xAxis as object,nameLocation:'middle',nameGap:34,nameTextStyle:{fontSize:10},axisLabel:{fontSize:10,rotate:20,interval:0,width:70,overflow:'truncate'}};
      option.yAxis={...option.yAxis as object,nameTextStyle:{fontSize:10},axisLabel:{fontSize:10,width:58,overflow:'truncate'}};
      option.visualMap={...option.visualMap as object,orient:'vertical',left:undefined,bottom:undefined,right:0,top:'middle',calculable:false,itemWidth:10,itemHeight:100,textStyle:{fontSize:9}};
    }
    if (config.kind==='scatter'&&(payload.coordinate_space?.startsWith('standardized')||payload.projection?.y_display_only)){
      option.grid={top:24,right:12,bottom:60,left:46};
      option.xAxis={...option.xAxis as object,nameGap:18,nameTextStyle:{fontSize:10},axisLabel:{fontSize:10,hideOverlap:true},splitNumber:3};
      option.yAxis={...option.yAxis as object,nameGap:10,nameTextStyle:{fontSize:10,align:'left'},axisLabel:{...(option.yAxis as {axisLabel?:object}).axisLabel,fontSize:10},splitNumber:3};
    }
    if (config.kind === 'donut' || config.kind === 'pie') {
      option.series = [{ ...(option.series as object[])[0], label: { show: false }, center: ['50%', '42%'], radius: config.kind === 'donut' ? ['42%', '68%'] : '68%' }];
    }
  }
  if(xFactor!==1){
    const horizontal=config.kind==='horizontal',axis=horizontal?option.yAxis:option.xAxis;
    if(axis&&!Array.isArray(axis)){const updated={...axis,prismDataScale:xFactor,name:`${config.x||'X'} (× ${xFactor.toExponential()})`,nameTextStyle:{fontSize:10,...(horizontal?{align:'left' as const}:{})},nameLocation:horizontal?'end' as const:'middle' as const,nameGap:horizontal?12:24};if(horizontal)option.yAxis=updated as EChartsOption['yAxis'];else option.xAxis=updated as EChartsOption['xAxis'];}
    if(compact&&!horizontal&&option.grid&&!Array.isArray(option.grid))option.grid={...option.grid,bottom:60};
  }
  if(valueFactor!==1){
    const horizontal=config.kind==='horizontal',axis=horizontal?option.xAxis:option.yAxis;
    if(axis&&!Array.isArray(axis)){
      const updated={...axis,prismDataScale:valueFactor,name:`${config.y||'Value'} (× ${valueFactor.toExponential()})`,nameTextStyle:{fontSize:10,...(!horizontal?{align:'left' as const}:{})},nameLocation:horizontal?'middle' as const:'end' as const,nameGap:horizontal?24:12};
      if(horizontal)option.xAxis=updated as EChartsOption['xAxis'];else option.yAxis=updated as EChartsOption['yAxis'];
    }
  }
  for (const key of ['xAxis','yAxis'] as const) {
    const axis=option[key];
    if(axis && !Array.isArray(axis) && axis.type==='time') axis.axisLabel={...axis.axisLabel,hideOverlap:true,formatter:{year:'{yyyy}',month:'{MMM} {yyyy}',day:'{MMM} {d}',hour:'{HH}:{mm}',minute:'{HH}:{mm}',second:'{HH}:{mm}:{ss}',millisecond:'{HH}:{mm}:{ss}.{SSS}'}};
  }
  if(payload.change_points?.length&&Array.isArray(option.series))option.series=option.series.map(series=>({...series,markLine:{silent:true,symbol:['none','none'],label:{show:false},lineStyle:{type:'dashed',color,opacity:.65},data:payload.change_points!.map(x=>({xAxis:x}))}}));
  return qualifyChart(option,payload,labels,compact);
}

/** Keep plotted coordinates, approximation and numerical failures visible in quiet widgets. */
function qualifyChart(option:EChartsOption,payload:ChartResult,labels:ChartLabels,compact=false):EChartsOption{
 const m=payload.distribution_summary;
 const annotate=(key:'xAxis'|'yAxis',name:string)=>{const axis=option[key];if(!axis)return;const updated=Array.isArray(axis)?axis.map((a,i)=>i===0?{...a,name}:a):{...axis,name,nameTextStyle:{...(axis as {nameTextStyle?:object}).nameTextStyle,fontSize:10}};if(key==='xAxis')option.xAxis=updated as EChartsOption['xAxis'];else option.yAxis=updated as EChartsOption['yAxis'];};
 if(m){const origin=m.measurement_origin_text||'0',factor=m.measurement_coordinate_scale||1,unit=!/^[-+]?0(?:\.0*)?$/.test(origin)?` (${labels.offsetScaled||'Offset and scaled coordinate'})`:factor!==1?` (× ${factor.toExponential(4)})`:'';
  if(payload.kind==='kde'){annotate('xAxis',`${payload.x_label||''}${unit}`);annotate('yAxis',`${labels.binnedDensity||'Binned density approximation'}${m.density_coordinate_scale!==1?`${compact?'\n':' '}(× ${m.density_coordinate_scale.toExponential(4)})`:''}`);}
  else annotate('yAxis',`${payload.y_label||''}${unit}${payload.kind==='violin'?` · ${labels.binnedDensity||'Binned density approximation'}`:(m.quantiles_approximate??m.approximate)?` · ${labels.approximateQuantiles||'Approximate quartiles'}`:''}`);
  option.tooltip={trigger:'item',renderMode:'richText',confine:true,formatter:(event:unknown)=>{const d=(event as {data:Record<string,unknown>}).data,r=(d.sourceRow||d.valueEvidence||{}) as Record<string,unknown>,group=m.groups.find(g=>g.group_key===r.group_key);return [r.label||r.group,d.outlierText!=null?`${labels.outliers}: ${d.outlierText}`:Array.isArray(r.values_text)?r.values_text.join(' / '):r.measurement_text!=null?String(r.measurement_text):r.median_text!=null?String(r.median_text):null,r.density_text!=null?String(r.density_text):null,group?.bandwidth_text?`${labels.bandwidth||'Applied bandwidth'}: ${group.bandwidth_text}`:null,`${labels.count||'Count'}: ${String(group?.valid_rows??r.count??'—')}`,r.outlier_count!=null?`${labels.displayedOutliers||'Displayed / total outliers'}: ${r.displayed_outlier_count}/${r.outlier_count}`:null,`${m.algorithm}; ${m.quantile_method||''}`].filter(Boolean).join('\n');}};
  option.aria={enabled:true,label:{description:`${m.algorithm}. N=${m.valid_rows}; excluded=${m.excluded_rows}. raw=${origin}+axis×${factor}. density×${m.density_coordinate_scale}`}};
 }
 if(payload.aggregation&&Number(payload.aggregation.omitted_groups)>0){const a=payload.aggregation,key=payload.kind==='horizontal'?'yAxis':'xAxis';annotate(key,`${labels.displayedGroups||'Displayed / full groups'}: ${a.displayed_groups}/${a.full_groups}`);}
 if(payload.aggregation){
  const failed=(payload.data as {value_status?:string}[]).filter(row=>row.value_status==='overflow'||row.value_status==='underflow');
  if(failed.length){const key=payload.kind==='horizontal'?'xAxis':'yAxis',axis=option[key],first=Array.isArray(axis)?axis[0]:axis;annotate(key,`${first?.name||payload.y_label||''} · ${failed.length} ${[...new Set(failed.map(row=>row.value_status==='overflow'?labels.numericOverflow||'Exceeds numeric range':labels.numericUnderflow||'Below numerical precision'))].join(' / ')}`);}
 }
 return option;
}
