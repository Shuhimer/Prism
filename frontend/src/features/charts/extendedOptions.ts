import {coordinateDomain,coordinateDomainBy,densityCoordinateDomain,aggregateXDomain} from './coordinateScale';
/** Bounded visual aggregates retain typed axes and linked filter predicates. */
import type { EChartsOption } from 'echarts';
import type { ChartConfig, ChartResult } from '../../types';
const escape=(value:unknown)=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]!));
export {escape as escapeTooltip};
const palette=['#6c5ce7','#38b9a0','#f2ad58','#68a6f1','#e67b9e'];
export function extendedOptions(config:Partial<ChartConfig>,p:ChartResult, interactive=false, compact=false,translate:(value:string)=>string=value=>value):EChartsOption {
  const state=(value:string)=>translate(value==='finite'?'Finite value':value==='overflow'?'Exceeds numeric range':value==='underflow'?'Below numerical precision':value.startsWith('unavailable')?'Unavailable':value);
  const rows=p.data as Record<string,any>[];
  const kind=p.kind,axis=p.x_axis_type||'category',zone=p.time_zone||'UTC';
  const dates=new Map<string,Intl.DateTimeFormat>(),clocks=new Map<string,Intl.DateTimeFormat>(),axisDates=new Map<string,Intl.DateTimeFormat>();
  const date=(value:number,displayZone=zone)=>{
    let format=dates.get(displayZone);
    if(!format){format=new Intl.DateTimeFormat('en-GB',{timeZone:displayZone,year:'numeric',month:'short',day:'2-digit',...(['day','week','month','quarter','year'].includes(p.time_unit||'')?{}:{hour:'2-digit',minute:'2-digit',...(p.time_unit==='raw'?{second:'2-digit',fractionalSecondDigits:3}:{})})});dates.set(displayZone,format);}
    return format.format(value);
  };
  // Axis ticks need a compact label; tooltip metadata keeps the full timestamp.
  const axisDate=(value:number,displayZone=zone)=> {
    const unit=p.time_unit;
    const dateOnly=['day','week','month','quarter','year'].includes(unit||'');
    const format:Intl.DateTimeFormatOptions={timeZone:displayZone,year:'numeric',month:'2-digit',...(['month','quarter','year'].includes(unit||'')?{}:{day:'2-digit'})};
    if(unit==='year') { delete format.month; format.year='numeric'; }
    let clockFormat=clocks.get(displayZone);
    if(!dateOnly&&!clockFormat){clockFormat=new Intl.DateTimeFormat('en-GB',{timeZone:displayZone,hour:'2-digit',minute:'2-digit',second:'2-digit',hourCycle:'h23'});clocks.set(displayZone,clockFormat);}
    const clock=dateOnly?[]:clockFormat!.formatToParts(value);
    const seconds=Number(clock.find(part=>part.type==='second')?.value||0),fraction=Math.abs(value%1000);
    const hasClock=fraction!==0||clock.some(part=>['hour','minute','second'].includes(part.type)&&Number(part.value)!==0);
    if(!dateOnly&&hasClock){format.hour='2-digit';format.minute='2-digit';format.hourCycle='h23';
      if(seconds!==0||fraction!==0||unit==='second')format.second='2-digit';
      if(fraction!==0)format.fractionalSecondDigits=3;
    }
    const key=JSON.stringify(format);let formatter=axisDates.get(key);
    if(!formatter){formatter=new Intl.DateTimeFormat('en-GB',format);axisDates.set(key,formatter);}
    return formatter.format(value).replace(', ', '\n');
  };
  const pointChart=kind==='scatter'||kind==='bubble';
  const keys=pointChart&&axis!=='category'?[]:[...new Set(rows.map(r=>r.x))];
  const keyIndexes=axis==='category'?new Map(keys.map((key,index)=>[key,index])):null;
  const firstLabels=new Map<any,any>();
  if(axis==='category')for(const row of rows)if(row.x===row.x&&!firstLabels.has(row.x))firstLabels.set(row.x,row.label);
  const keyIndex=(value:any)=>value===value?(keyIndexes?.get(value)??-1):-1;
  const label=(value:any)=>axis==='time'?date(value):String((axis==='category'?firstLabels.get(value):value)??value??'(missing)');
  const timeAxis=(name:string,type:string,displayZone=zone)=>({type,name:type==='time'?`${name} (${displayZone})`:name,nameLocation:'middle',nameGap:30,axisLabel:type==='time'?{formatter:(v:number)=>axisDate(v,displayZone),hideOverlap:true}:{hideOverlap:true}});
  const xProjection=aggregateXDomain(kind,p),xFactor=xProjection?.factor||1;
  const coordinate=(r:any)=>axis==='category'?keyIndex(r.x):r.x/xFactor;
  const item=(r:any,index:number,value:any)=>({value,sourceRow:r,linkedSelection:p.selections?.[index],meta:{[p.x_label||config.x||'X']:label(r.x??r.label),...(r.x_end>r.x?{[translate('Range end')]:label(r.x_end)}:{}),...(r.y!=null?{Y:p.y_axis_type==='time'?date(r.y,p.y_time_zone):r.y}:{}),...(r.group!=null?{[translate('Series')]:r.group}:{}),[translate('Value')]:r.value,...(r.raw_value!=null?{[translate('Raw value')]:r.raw_value}:{}),...(r.raw_value_text!=null?{[translate('Raw value text')]:r.raw_value_text}:{}),...(r.raw_value_status?{[translate('Raw value status')]:state(r.raw_value_status)}:{}),...(r.cumulative_text!=null?{[translate('Cumulative share text')]:r.cumulative_text}:{}),...(r.cumulative_status?{[translate('Cumulative share status')]:state(r.cumulative_status)}:{}),...(r.value_text!=null?{[translate('Value text')]:r.value_text}:{}),...(r.value_status?{[translate('Numeric status')]:state(r.value_status)}:{}),...(r.measurement_text!=null?{[translate('Measurement')]:r.measurement_text}:{}),...(r.density_text!=null?{[translate('Density')]:r.density_text}:{}),...(r.contributing_count!=null?{[translate('Contributing rows')]:r.contributing_count}:{}),...(r.source_count!=null?{[translate('Source rows')]:r.source_count}:{}),...(r.excluded_count!=null?{[translate('Excluded rows')]:r.excluded_count}:{}),...(r.lower!=null?{[translate('Lower')]:r.lower,[translate('Upper')]:r.upper}:{}),...(r.target!=null?{[translate('Target')]:r.target}:{})}});
  const option:any={animation:false,useUTC:true,aria:{enabled:true},color:[config.color||palette[0],...palette.filter(c=>c!==(config.color||palette[0]))],grid:{left:80,right:55,top:40,bottom:85},xAxis:{...timeAxis(p.x_label||config.x||'X',axis),...(axis==='category'?{data:keys.map(label)}:{})},yAxis:timeAxis(p.y_label||config.y||'Value',p.y_axis_type||'value',p.y_time_zone),legend:{bottom:0,type:'scroll'},tooltip:{trigger:'item',confine:true,formatter:(event:any)=>{const data=event.data||{};return Object.entries(data.meta||{Name:event.name,Value:data.value??event.value}).map(([k,v])=>`${escape(k)}: ${escape(Array.isArray(v)?v.join(', '):v)}`).join('<br/>');}}};
  let pointAxisNames=false;
  const valueKinds=['line','area','bar','horizontal','stacked','grouped','stacked_area','multi_line','combo','pareto','bullet','interval'];
  const engineering=valueKinds.includes(kind)&&!p.coordinate_space&&!p.distribution_summary;
  const primaryFactor=engineering?coordinateDomain(rows.flatMap(row=>kind==='interval'?[row.value,row.lower,row.upper]:kind==='bullet'?[row.value,row.target]:[row.value])).factor:1;
  const secondaryFactor=engineering&&kind==='combo'?coordinateDomain(rows.map(row=>row.secondary)).factor:1;
  const value=(raw:any,factor=primaryFactor)=>raw==null?raw:typeof raw==='number'?raw/factor:raw;

  if(['line','area','bar','horizontal','stacked','grouped','percent_stacked','stacked_area','multi_line','combo','pareto','bullet','kde','waterfall','pie','donut','radar','funnel','treemap'].includes(kind)){
    const groups=[...new Set(rows.map(r=>r.group??p.y_label??'Value'))];
    const line=['line','area','multi_line','stacked_area','kde'].includes(kind);
    const groupPoints=new Map<any,number[]>(),groupIndexes=new Map<any,Map<any,number>>();
    rows.forEach((row,index)=>{
      const group=row.group??p.y_label??'Value';
      if(!groupPoints.has(group)){groupPoints.set(group,[]);groupIndexes.set(group,new Map());}
      groupPoints.get(group)!.push(index);
      const indexes=groupIndexes.get(group)!;
      if(row.x===row.x&&!indexes.has(row.x))indexes.set(row.x,index);
    });
    const barCoordinates=(position:unknown,measure:unknown)=>kind==='horizontal'?[measure,position]:[position,measure];
    option.series=groups.map(group=>({type:line?'line':'bar',name:String(group),showSymbol:rows.length<200,connectNulls:false,...(['stacked','percent_stacked','stacked_area'].includes(kind)?{stack:'total'}:{}),...(['area','stacked_area'].includes(kind)?{areaStyle:{opacity:.35}}:{}),data:kind==='kde'?(groupPoints.get(group)||[]).map(i=>item(rows[i],i,[coordinate(rows[i]),rows[i].value])):keys.map(x=>{const i=(x===x?groupIndexes.get(group)?.get(x):undefined)??-1;return i<0?{value:barCoordinates(axis==='category'?keyIndex(x):x,null)}:item(rows[i],i,barCoordinates(coordinate(rows[i]),value(rows[i].value)));})}));
    if(kind==='percent_stacked'){option.yAxis.max=100;option.yAxis.name='%';}
    if(kind==='combo'&&config.presentation?.combo_points){
      for(const series of option.series){series.type='scatter';series.symbolSize=8;}
    }
    if(kind==='combo'||kind==='pareto'){
      const second=kind==='combo'?'secondary':'cumulative';
      option.yAxis=[option.yAxis,{type:'value',name:kind==='combo'?config.secondary_y:'Cumulative %',position:'right',...(kind==='pareto'?{min:0,max:100}:{}),splitLine:{show:false}}];
      option.series.push({type:'line',name:option.yAxis[1].name,yAxisIndex:1,data:rows.map((r,i)=>item({...r,value:r[second]},i,[coordinate(r),value(r[second],kind==='combo'?secondaryFactor:1)]))});
    }
    if(kind==='horizontal'){
      [option.xAxis,option.yAxis]=[option.yAxis,option.xAxis];
      if(axis==='category'&&config.sort_by==='value')option.yAxis.inverse=true;
    }
    if(kind==='bullet'){
      option.series[0].barWidth=16;
      option.series.push({type:'scatter',name:'Target',symbol:'rect',symbolSize:[28,4],data:rows.map((r,i)=>item({...r,value:r.target},i,[coordinate(r),value(r.target)]))});
    }
    // Sorting extensions preserve the original categorical chart semantics.
    if(['pie','donut','radar','funnel','treemap','waterfall'].includes(kind))return categorical(config,p,option,item,xFactor);
  }else if(kind==='interval'){
    option.series=[{type:'custom',name:'Supplied interval',itemStyle:{color:config.color||palette[0]},renderItem:(_params:any,api:any)=>{
      const low=api.coord([api.value(0),api.value(1)]),high=api.coord([api.value(0),api.value(2)]);
      return {type:'group',children:[{type:'line',shape:{x1:low[0],y1:low[1],x2:high[0],y2:high[1]},style:{stroke:config.color||palette[0],lineWidth:2}},...[low,high].map(q=>({type:'line',shape:{x1:q[0]-7,y1:q[1],x2:q[0]+7,y2:q[1]},style:{stroke:config.color||palette[0],lineWidth:2}}))]};},encode:{x:0,y:[1,2]},data:rows.map((r,i)=>item(r,i,[coordinate(r),value(r.lower),value(r.upper)]))},{type:'line',name:config.y,data:rows.map((r,i)=>item(r,i,[coordinate(r),value(r.value)]))}];
    if(rows.length>1)option.series.unshift({type:'custom',name:'Interval envelope',silent:true,z:0,data:[[0]],renderItem:(_params:any,api:any)=>({type:'polygon',shape:{points:[...rows.map(r=>api.coord([coordinate(r),value(r.lower)])),...rows.slice().reverse().map(r=>api.coord([coordinate(r),value(r.upper)]))]},style:{fill:config.color||palette[0],opacity:.15}})});
  }else if(kind==='matrix_heatmap'||kind==='density2d'){
    const matrix=kind==='matrix_heatmap',ys=[...new Set(rows.map(r=>r.group))];
    const ysIndexes=new Map<any,number>();ys.forEach((value,index)=>{if(value===value)ysIndexes.set(value,index);});
    const dx=densityCoordinateDomain(rows.flatMap(r=>[r.x,r.x_end])),dy=densityCoordinateDomain(rows.flatMap(r=>[r.y,r.y_end])),xf=matrix||axis==='time'?1:dx.factor,yf=matrix||p.y_axis_type==='time'?1:dy.factor,constants=p.density2d?.constant_axes||{},xo=matrix||axis==='time'?0:dx.origin,yo=matrix||p.y_axis_type==='time'?0:dy.origin;
    if(!matrix){
      pointAxisNames=true;
      const name=(column:string,factor:number,constant:boolean,origin:number)=>`${column}${origin?`\n${origin.toExponential()} + axis × ${factor}`:''}${!origin&&factor!==1?` (× ${factor.toExponential(4)})`:''}${constant?` · ${translate('Constant value')}`:''}`;
      option.xAxis={...option.xAxis,name:name(option.xAxis.name,xf,Object.hasOwn(constants,'x'),xo),...(axis!=='time'&&(xo!==0||xf!==1||Object.hasOwn(constants,'x'))?{min:dx.min,max:dx.max}:{})};
      option.yAxis={...option.yAxis,name:name(option.yAxis.name,yf,Object.hasOwn(constants,'y'),yo),...(p.y_axis_type!=='time'&&(yo!==0||yf!==1||Object.hasOwn(constants,'y'))?{min:dy.min,max:dy.max}:{})};
      for(const [key,type] of [['xAxis',axis],['yAxis',p.y_axis_type||'value']])if(type!=='time'&&Object.hasOwn(constants,key==='xAxis'?'x':'y'))option[key].axisLabel={...option[key].axisLabel,formatter:(value:number)=>Number(value.toPrecision(6)).toString()};
      option.tooltip={trigger:'item',renderMode:'html',enterable:false,confine:true,padding:4,extraCssText:'pointer-events:none;max-width:calc(100% - 16px);white-space:normal;overflow-wrap:anywhere;',position:(point:number[],_params:any,_element:any,_rect:any,size:{contentSize:number[];viewSize:number[]})=>{const [width,height]=size.contentSize,[viewWidth,viewHeight]=size.viewSize;return [Math.max(0,Math.min(viewWidth-width,point[0]+12+width<=viewWidth?point[0]+12:point[0]-width-12)),Math.max(0,Math.min(viewHeight-height,point[1]+12+height<=viewHeight?point[1]+12:point[1]-height-12))];},formatter:(event:any)=>{const r=event.data?.sourceRow;if(!r)return '';return [`${p.x_label||config.x||'X'}: ${axis==='time'?date(r.x):r.x}${Object.hasOwn(constants,'x')?'':` – ${axis==='time'?date(r.x_end):r.x_end}`}`,`${p.y_label||config.y||'Y'}: ${p.y_axis_type==='time'?date(r.y,p.y_time_zone):r.y}${Object.hasOwn(constants,'y')?'':` – ${p.y_axis_type==='time'?date(r.y_end,p.y_time_zone):r.y_end}`}`,`${translate('Count')}: ${r.value}`].map(escape).join('<br/>');}};
      option.aria={enabled:true,label:{description:[...Object.keys(constants).map(key=>`${translate('Constant value')}: ${key==='x'?p.x_label||config.x:p.y_label||config.y}`),p.density2d?`${translate('Count')}: ${p.density2d.valid_rows}; ${translate('Excluded rows')}: ${p.density2d.excluded_rows}; ${translate('Requested bins')}: ${p.density2d.bins_requested??'—'}; ${translate('Effective bins')}: X ${p.density2d.bins_actual?.x??'—'}, Y ${p.density2d.bins_actual?.y??'—'}`:null,`${translate('Offset and scaled coordinate')}: X = ${xo} + axis × ${xf}; Y = ${yo} + axis × ${yf}`].filter(Boolean).join('. ')}};
    }

    if(matrix)option.yAxis={type:'category',name:config.group,data:ys.map(v=>String(v??'(missing)'))};
    const values=rows.map(r=>r.value).filter(v=>typeof v==='number'&&Number.isFinite(v)),colorFactor=matrix?coordinateDomain(values).factor:1,colorValues=values.map(v=>v/colorFactor),colorMin=Math.min(0,...colorValues),colorMax=Math.max(0,...colorValues);option.visualMap={min:colorMin,max:colorMax===colorMin?colorMin+1:colorMax,...(matrix?{formatter:(v:number,upper?:number)=>`${Number(v.toPrecision(6))}${upper==null?'':` – ${Number(upper.toPrecision(6))}`}${colorFactor!==1?` × ${colorFactor.toExponential()}`:''}`} :{}),dimension:4,calculable:true,orient:'horizontal',bottom:0,left:'center',itemWidth:10,itemHeight:110,padding:2,textGap:4,inRange:{color:['#eff3ff','#6c5ce7','#281279']}};delete option.legend;
    const xs=keys.filter(x=>typeof x==='number').sort((a,b)=>a-b);const step=xs.length>1?Math.min(...xs.slice(1).map((v,i)=>v-xs[i])):1;
    option.series=[{type:'custom',renderItem:(_params:any,api:any)=>{
      const a=api.coord([api.value(0),api.value(2)]),b=api.coord([api.value(1),api.value(3)]);
      let x=Math.min(a[0],b[0]),y=Math.min(a[1],b[1]),width=Math.abs(b[0]-a[0]),height=Math.abs(b[1]-a[1]);
      if(matrix){
        // Ordinal coordinates round fractional indexes. Offset the cell in pixels.
        const center=api.coord([(api.value(0)+api.value(1))/2,(api.value(2)+api.value(3))/2]);
        height=Math.abs(api.size([0,1])[1]);y=center[1]-height/2;
        if(axis==='category'){width=Math.abs(api.size([1,0])[0]);x=center[0]-width/2;}
      }
      const visible={type:'rect',name:'occupied-bin',shape:{x,y,width:Math.max(1,width),height:Math.max(1,height)},style:{fill:api.visual('color'),stroke:'#ffffff',lineWidth:.5}};
      const constantX=!matrix&&Object.hasOwn(constants,'x')&&api.value(0)===api.value(1),constantY=!matrix&&Object.hasOwn(constants,'y')&&api.value(2)===api.value(3);
      return constantX||constantY?{type:'group',children:[{type:'rect',name:'constant-axis-hit-target',shape:{x:constantX?a[0]-3:x,y:constantY?a[1]-3:y,width:constantX?6:visible.shape.width,height:constantY?6:visible.shape.height},style:{fill:'rgba(0,0,0,0)'}},visible]}:visible;
    },encode:{x:[0,1],y:[2,3]},data:rows.map((r,i)=>item(r,i,matrix?[coordinate(r)-(axis==='category'?.5:0),(axis==='category'?coordinate(r)+.5:r.x_end>r.x?r.x_end:r.x+step),(ysIndexes.get(r.group)??-1)-.5,(ysIndexes.get(r.group)??-1)+.5,value(r.value,colorFactor)]:[(r.x-xo)/xf,(r.x_end-xo)/xf,(r.y-yo)/yf,(r.y_end-yo)/yf,r.value]))}];
  }else if(kind==='violin'||kind==='box'){
    const format=(r:any)=>p.group_axis_type==='time'?date(r.x):String(r.label);
    option.xAxis={type:'category',data:rows.map(format)};
    if(kind==='box')option.series=[{type:'boxplot',data:rows.map((r,i)=>item(r,i,r.values))},{type:'scatter',name:'Outliers',symbolSize:5,data:rows.flatMap((r,i)=>(r.outliers||[]).map((v:number,j:number)=>({...item({...r,value:v},i,[i,v]),outlierText:r.outlier_texts?.[j]})))}];
    else option.series=[{type:'custom',encode:{x:0,y:[1,2]},renderItem:(params:any,api:any)=>{
      const row=rows[params.dataIndex],max=Math.max(...row.density.map((d:number[])=>d[1]));
      const middle=api.coord([params.dataIndex,row.median])[0],width=Math.abs(api.size([1,0])[0])*.42;
      const half=row.density.map((d:number[])=>[middle+width*d[1]/max,api.coord([params.dataIndex,d[0]])[1]]);
      const other=[...row.density].reverse().map((d:number[])=>[middle-width*d[1]/max,api.coord([params.dataIndex,d[0]])[1]]);
      return {type:'polygon',shape:{points:[...half,...other]},style:{fill:config.color||palette[0],opacity:.65,stroke:config.color||palette[0]}};
    },data:rows.map((r,i)=>item({...r,value:r.median},i,[i,r.density[0][0],r.density.at(-1)[0]]))}];
  }else if(kind==='sankey'){
    delete option.xAxis;delete option.yAxis;delete option.grid;delete option.legend;
    option.series=[{type:'sankey',data:p.nodes,links:rows.map((r,i)=>({...r,linkedSelection:p.selections?.[i],meta:{Source:r.source,[translate('Target')]:r.target,[translate('Value')]:r.value}})),emphasis:{focus:'adjacency'},lineStyle:{color:'source',curveness:.5}}];
  }else if(kind==='sunburst'){
    delete option.xAxis;delete option.yAxis;delete option.grid;delete option.legend;
    option.series=[{type:'sunburst',data:rows,radius:['10%','88%'],nodeClick:false,label:{rotate:'radial'}}];
  }else if(kind==='calendar'){
    delete option.xAxis;delete option.yAxis;delete option.grid;delete option.legend;
    const years=p.years||[];option.calendar=years.map((year,i)=>({range:year,top:`${10+i*72/years.length}%`,height:`${56/years.length}%`,cellSize:['auto','auto'],left:65,right:20,yearLabel:{position:'left',fontSize:14}}));
    option.visualMap={min:Math.min(0,...rows.map(r=>r.value)),max:Math.max(1,...rows.map(r=>r.value)),calculable:true,orient:'horizontal',bottom:0,left:'center',itemWidth:10,itemHeight:110,padding:2,textGap:4,inRange:{color:['#eff3ff','#6c5ce7']}};
    option.series=years.map((year,i)=>({type:'heatmap',coordinateSystem:'calendar',calendarIndex:i,data:rows.flatMap((r,index)=>r.date.startsWith(year)?[item(r,index,[r.date,r.value])]:[])}));
  }else if(kind==='parallel'){
    delete option.xAxis;delete option.yAxis;delete option.grid;
    option.parallel={left:80,right:50,top:40,bottom:60};option.parallelAxis=p.dimensions?.map((d,i)=>({id:`prism-dimension-${i}`,realtime:false,dim:i,name:d.name,type:'value',scale:true,axisLabel:d.type==='time'?{formatter:(v:number)=>axisDate(v,d.time_zone)}:{}}));
    option.series=[{type:'parallel',lineStyle:{opacity:.3},data:rows.map((r,i)=>({...item(r,i,r.values),meta:Object.fromEntries((p.dimensions||[]).map((d,j)=>[d.name,d.type==='time'?date(r.values[j],d.time_zone):r.values[j]]))}))}];
  }else if(kind==='scatter_matrix'){
    const dims=p.dimensions||[],n=dims.length;option.grid=[];option.xAxis=[];option.yAxis=[];option.series=[];delete option.legend;
    for(let y=0;y<n;y++)for(let x=0;x<n;x++){
      const index=y*n+x;option.grid.push({id:`prism-grid-${index}`,left:`${7+x*88/n}%`,top:`${5+y*85/n}%`,width:`${72/n}%`,height:`${65/n}%`});
      option.xAxis.push({...timeAxis(dims[x].name,dims[x].type,dims[x].time_zone),gridIndex:index,name:x===y?dims[x].name:'',nameGap:15,axisLabel:{...timeAxis('',dims[x].type,dims[x].time_zone).axisLabel,show:y===n-1}});
      option.yAxis.push({...timeAxis(dims[y].name,dims[y].type,dims[y].time_zone),gridIndex:index,name:'',axisLabel:{...timeAxis('',dims[y].type,dims[y].time_zone).axisLabel,show:x===0}});
      option.series.push({type:'scatter',xAxisIndex:index,yAxisIndex:index,symbolSize:3,itemStyle:{opacity:.4},data:rows.map((r,i)=>({...item(r,i,[r.values[x],r.values[y]]),meta:{[dims[x].name]:dims[x].type==='time'?date(r.values[x],dims[x].time_zone):r.values[x],[dims[y].name]:dims[y].type==='time'?date(r.values[y],dims[y].time_zone):r.values[y]}}))});
    }
  }else if(kind==='geo'){
    delete option.xAxis;delete option.yAxis;delete option.grid;delete option.legend;
    option.geo={map:'prism-world',roam:true,label:{show:false},itemStyle:{areaColor:'#d5dbe3',borderColor:'#8893a2'},emphasis:{label:{show:false},itemStyle:{areaColor:'#bec8d8'}}};
    option.series=[{type:'scatter',coordinateSystem:'geo',symbolSize:(value:number[])=>Math.max(4,Math.min(28,Math.sqrt(Math.abs(value[2]||1))*3)),data:rows.map((r,i)=>({...item(r,i,[r.x,r.y,r.size]),meta:{Longitude:r.x,Latitude:r.y,Size:r.size}}))}];
  }else if(pointChart){
    const xDomain=axis==='time'?null:coordinateDomainBy(rows,row=>row.x);
    const yDomain=p.y_axis_type==='time'?null:coordinateDomainBy(rows,row=>row.y);
    const xf=xDomain?.factor||1,yf=yDomain?.factor||1;
    if(xDomain&&xf!==1)option.xAxis={...option.xAxis,prismDataScale:xf,name:`${p.x_label||config.x||'X'} (× ${xf.toExponential(4)})`,min:xDomain.min,max:xDomain.max};
    if(yDomain&&yf!==1)option.yAxis={...option.yAxis,prismDataScale:yf,name:`${p.y_label||config.y||'Y'} (× ${yf.toExponential(4)})`,min:yDomain.min,max:yDomain.max};
    pointAxisNames=xf!==1||yf!==1||axis==='time'||p.y_axis_type==='time';
    const defaultGroup=p.y_label??'Value';
    // Grouped series indexes differ from the source indexes used for raw tooltips.
    option.tooltip={trigger:'item',confine:true,formatter:(event:{data?:{sourceIndex?:number}})=>{
      const index=event.data?.sourceIndex;
      if(index===undefined)return '';
      const row=rows[index];
      return [
        `X · ${p.x_label||config.x||'X'}: ${axis==='time'?date(row.x):row.x}`,
        `Y · ${p.y_label||config.y||'Y'}: ${p.y_axis_type==='time'?date(row.y,p.y_time_zone):row.y}`,
        `${translate('Series group')}: ${row.group??defaultGroup}`,
      ].map(escape).join('<br/>');
    }};
    if(interactive)option.brush={toolbox:['rect','clear'],xAxisIndex:0,yAxisIndex:0,brushMode:'single'};
    type Point={value:(number|null)[];sourceIndex:number;linkedSelection?:NonNullable<ChartResult['selections']>[number];sourceRow?:Record<string,unknown>};
    const pointGroups=new Map<unknown,Point[]>();
    rows.forEach((row,index)=>{
      const group=row.group??defaultGroup;
      let points=pointGroups.get(group);
      if(!points){points=[];pointGroups.set(group,points);}
      const point:Point={
        value:[row.x==null?null:row.x/xf,row.y==null?null:row.y/yf,row.size],
        sourceIndex:index,
        linkedSelection:p.selections?.[index],
      };
      if(p.distribution_summary)point.sourceRow=row;
      points.push(point);
    });
    const symbolSize=kind==='bubble'?(v:number[])=>Math.max(4,Math.min(36,Math.sqrt(v[2]||1)*3)):7;
    option.series=[...pointGroups].map(([group,data])=>({type:'scatter',name:String(group),symbolSize,data}));
  }
  if(xFactor!==1){
    const key=kind==='horizontal'?'yAxis':'xAxis',axis=Array.isArray(option[key])?option[key][0]:option[key];
    if(axis){axis.prismDataScale=xFactor;axis.name=`${axis.name||p.x_label||config.x||'X'} (× ${xFactor.toExponential()})`;}
    pointAxisNames=true;
  }
  if(primaryFactor!==1){
    const key=kind==='horizontal'?'xAxis':'yAxis',axis=Array.isArray(option[key])?option[key][0]:option[key];
    if(axis){axis.prismDataScale=primaryFactor;axis.name=`${axis.name||p.y_label||config.y||translate('Value')} (× ${primaryFactor.toExponential()})`;}
    pointAxisNames=true;
  }
  if(secondaryFactor!==1&&Array.isArray(option.yAxis)&&option.yAxis[1]){option.yAxis[1].name=`${option.yAxis[1].name||config.secondary_y||translate('Value')} (× ${secondaryFactor.toExponential()})`;pointAxisNames=true;}
  if(compact&&option.grid&&!Array.isArray(option.grid)){
    if(kind==='density2d')option.visualMap={...option.visualMap,orient:'vertical',left:undefined,bottom:undefined,right:0,top:'middle',calculable:false,itemWidth:8,itemHeight:80};
    option.grid={left:55,right:kind==='density2d'?46:kind==='combo'||kind==='pareto'?48:20,top:kind==='kde'?24:28,bottom:kind==='kde'?64:pointAxisNames?60:option.visualMap?62:42};
    for(const key of ['xAxis','yAxis']){const axes=Array.isArray(option[key])?option[key]:[option[key]];for(const a of axes)if(a){if(!pointAxisNames){a.name='';if(kind==='kde'&&key==='xAxis')a.nameGap=22;}else{a.nameTextStyle={...a.nameTextStyle,fontSize:10};a.nameGap=key==='xAxis'?24:12;if(key==='yAxis'){a.nameLocation='end';a.nameTextStyle.align='left';}}a.splitNumber=3;a.axisLabel={...a.axisLabel,hideOverlap:true};}}
  }
  return option as EChartsOption;
}
function categorical(config:Partial<ChartConfig>,p:ChartResult,option:any,item:(row:any,index:number,value:any)=>any,xFactor=1):EChartsOption {
  const rows=p.data as any[],kind=p.kind;
  if(kind==='waterfall'){
    let total=0;const base:number[]=[],raw=rows.map(r=>r.value||0);
    for(const v of raw){base.push(v>=0?total:total+v);total+=v;}
    // chartOption has already validated original raw prefixes; never scale the guard itself.
    const factor=coordinateDomain([...base,...raw.map(Math.abs),total]).factor;
    const values=rows.map((r,i)=>({...item(r,i,p.x_axis_type&&p.x_axis_type!=='category'?[r.x/xFactor,Math.abs(raw[i])/factor]:Math.abs(raw[i])/factor),itemStyle:{color:raw[i]<0?'#e67b9e':config.color}}));
    if(xFactor!==1)option.xAxis={...option.xAxis,name:`${option.xAxis.name||config.x||'X'} (× ${xFactor.toExponential()})`};
    if(factor!==1||xFactor!==1)option.tooltip={...option.tooltip,renderMode:'html',enterable:false,padding:4,extraCssText:'pointer-events:none;max-width:calc(100% - 16px);white-space:normal;overflow-wrap:anywhere;'};
    if(factor!==1)option.yAxis={...option.yAxis,name:`${option.yAxis.name||config.y||'Value'} (× ${factor.toExponential()})`,nameLocation:'end',nameGap:12,nameTextStyle:{fontSize:10,align:'left'}};
    option.series=[{type:'bar',stack:'total',silent:true,itemStyle:{color:'transparent'},data:base.map((v,i)=>p.x_axis_type&&p.x_axis_type!=='category'?[rows[i].x/xFactor,v/factor]:v/factor)},{type:'bar',stack:'total',data:values}];return option;
  }
  delete option.xAxis;delete option.yAxis;delete option.grid;
  const data=rows.map((r,i)=>({...item(r,i,r.value),name:String(r.label??'(missing)')}));
  if(kind==='radar'){
    option.radar={indicator:data.map(d=>({name:d.name,max:Math.max(1,...rows.map(r=>r.value))*1.1}))};option.series=[{type:'radar',data:[{value:rows.map(r=>r.value)}]}];
  }else option.series=[{type:kind==='donut'?'pie':kind,data,...(kind==='donut'?{radius:['45%','75%']}:{})}];
  return option;
}
