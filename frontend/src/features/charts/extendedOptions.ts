/** Bounded visual aggregates retain typed axes and linked filter predicates. */
import type { EChartsOption } from 'echarts';
import type { ChartConfig, ChartResult } from '../../types';
const escape=(value:unknown)=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]!));
const palette=['#6c5ce7','#38b9a0','#f2ad58','#68a6f1','#e67b9e'];
export function extendedOptions(config:Partial<ChartConfig>,p:ChartResult, interactive=false, compact=false):EChartsOption {
  const rows=p.data as Record<string,any>[];
  const kind=p.kind,axis=p.x_axis_type||'category',zone=p.time_zone||'UTC';
  const date=(value:number,displayZone=zone)=>new Intl.DateTimeFormat('en-GB',{timeZone:displayZone,year:'numeric',month:'short',day:'2-digit',...(p.time_unit==='day'||p.time_unit==='week'||p.time_unit==='month'||p.time_unit==='quarter'||p.time_unit==='year'?{}:{hour:'2-digit',minute:'2-digit',...(p.time_unit==='raw'?{second:'2-digit',fractionalSecondDigits:3}:{})})}).format(value);
  // Axis ticks need a compact label; tooltip metadata keeps the full timestamp.
  const axisDate=(value:number,displayZone=zone)=> {
    const unit=p.time_unit;
    const dateOnly=['day','week','month','quarter','year'].includes(unit||'');
    const format:Intl.DateTimeFormatOptions={timeZone:displayZone,year:'numeric',month:'2-digit',...(['month','quarter','year'].includes(unit||'')?{}:{day:'2-digit'})};
    if(unit==='year') { delete format.month; format.year='numeric'; }
    const clock=new Intl.DateTimeFormat('en-GB',{timeZone:displayZone,hour:'2-digit',minute:'2-digit',second:'2-digit',hourCycle:'h23'}).formatToParts(value);
    const seconds=Number(clock.find(part=>part.type==='second')?.value||0),fraction=Math.abs(value%1000);
    const hasClock=fraction!==0||clock.some(part=>['hour','minute','second'].includes(part.type)&&Number(part.value)!==0);
    if(!dateOnly&&hasClock){format.hour='2-digit';format.minute='2-digit';format.hourCycle='h23';
      if(seconds!==0||fraction!==0||unit==='second')format.second='2-digit';
      if(fraction!==0)format.fractionalSecondDigits=3;
    }
    return new Intl.DateTimeFormat('en-GB',format).format(value).replace(', ', '\n');
  };
  const keys=[...new Set(rows.map(r=>r.x))];
  const label=(value:any)=>axis==='time'?date(value):String((axis==='category'?rows.find(r=>r.x===value)?.label:value)??value??'(missing)');
  const timeAxis=(name:string,type:string,displayZone=zone)=>({type,name:type==='time'?`${name} (${displayZone})`:name,nameLocation:'middle',nameGap:30,axisLabel:type==='time'?{formatter:(v:number)=>axisDate(v,displayZone),hideOverlap:true}:{hideOverlap:true}});
  const coordinate=(r:any)=>axis==='category'?keys.indexOf(r.x):r.x;
  const item=(r:any,index:number,value:any)=>({value,linkedSelection:p.selections?.[index],meta:{[p.x_label||config.x||'X']:label(r.x??r.label),...(r.x_end>r.x?{'Range end':label(r.x_end)}:{}),...(r.y!=null?{Y:p.y_axis_type==='time'?date(r.y,p.y_time_zone):r.y}:{}),...(r.group!=null?{Series:r.group}:{}),Value:r.value,...(r.raw_value!=null?{'Raw value':r.raw_value}:{}),...(r.lower!=null?{Lower:r.lower,Upper:r.upper}:{}),...(r.target!=null?{Target:r.target}:{})}});
  const option:any={animation:false,useUTC:true,aria:{enabled:true},color:[config.color||palette[0],...palette.filter(c=>c!==(config.color||palette[0]))],grid:{left:80,right:55,top:40,bottom:85},xAxis:{...timeAxis(p.x_label||config.x||'X',axis),...(axis==='category'?{data:keys.map(label)}:{})},yAxis:timeAxis(p.y_label||config.y||'Value',p.y_axis_type||'value',p.y_time_zone),legend:{bottom:0,type:'scroll'},tooltip:{trigger:'item',confine:true,formatter:(event:any)=>{const data=event.data||{};return Object.entries(data.meta||{Name:event.name,Value:data.value??event.value}).map(([k,v])=>`${escape(k)}: ${escape(Array.isArray(v)?v.join(', '):v)}`).join('<br/>');}}};
  const groups=[...new Set(rows.map(r=>r.group??p.y_label??'Value'))];
  if(['line','area','bar','horizontal','stacked','grouped','percent_stacked','stacked_area','multi_line','combo','pareto','bullet','kde','waterfall','pie','donut','radar','funnel','treemap'].includes(kind)){
    const line=['line','area','multi_line','stacked_area','kde'].includes(kind);
    option.series=groups.map(group=>({type:line?'line':'bar',name:String(group),showSymbol:rows.length<200,connectNulls:false,...(['stacked','percent_stacked','stacked_area'].includes(kind)?{stack:'total'}:{}),...(['area','stacked_area'].includes(kind)?{areaStyle:{opacity:.35}}:{}),data:kind==='kde'?rows.flatMap((r,i)=>(r.group??p.y_label??'Value')===group?[item(r,i,[coordinate(r),r.value])]:[]):keys.map(x=>{const i=rows.findIndex(r=>r.x===x&&(r.group??p.y_label??'Value')===group);return i<0?{value:[axis==='category'?keys.indexOf(x):x,null]}:item(rows[i],i,[coordinate(rows[i]),rows[i].value]);})}));
    if(kind==='percent_stacked'){option.yAxis.max=100;option.yAxis.name='%';}
    if(kind==='combo'||kind==='pareto'){
      const second=kind==='combo'?'secondary':'cumulative';
      option.yAxis=[option.yAxis,{type:'value',name:kind==='combo'?config.secondary_y:'Cumulative %',position:'right',...(kind==='pareto'?{min:0,max:100}:{}),splitLine:{show:false}}];
      option.series.push({type:'line',name:option.yAxis[1].name,yAxisIndex:1,data:rows.map((r,i)=>item({...r,value:r[second]},i,[coordinate(r),r[second]]))});
    }
    if(kind==='horizontal'){
      [option.xAxis,option.yAxis]=[option.yAxis,option.xAxis];
      option.series[0].data=rows.map((r,i)=>item(r,i,[r.value,coordinate(r)]));
    }
    if(kind==='bullet'){
      option.series[0].barWidth=16;
      option.series.push({type:'scatter',name:'Target',symbol:'rect',symbolSize:[28,4],data:rows.map((r,i)=>item({...r,value:r.target},i,[coordinate(r),r.target]))});
    }
    // Sorting extensions preserve the original categorical chart semantics.
    if(['pie','donut','radar','funnel','treemap','waterfall'].includes(kind))return categorical(config,p,option,item);
  }else if(kind==='interval'){
    option.series=[{type:'custom',name:'Supplied interval',renderItem:(_params:any,api:any)=>{
      const low=api.coord([api.value(0),api.value(1)]),high=api.coord([api.value(0),api.value(2)]);
      return {type:'group',children:[{type:'line',shape:{x1:low[0],y1:low[1],x2:high[0],y2:high[1]},style:{stroke:config.color||palette[0],lineWidth:2}},...[low,high].map(q=>({type:'line',shape:{x1:q[0]-7,y1:q[1],x2:q[0]+7,y2:q[1]},style:{stroke:config.color||palette[0],lineWidth:2}}))]};},encode:{x:0,y:[1,2]},data:rows.map((r,i)=>item(r,i,[coordinate(r),r.lower,r.upper]))},{type:'line',name:config.y,data:rows.map((r,i)=>item(r,i,[coordinate(r),r.value]))}];
    if(rows.length>1)option.series.unshift({type:'custom',name:'Interval envelope',silent:true,z:0,data:[[0]],renderItem:(_params:any,api:any)=>({type:'polygon',shape:{points:[...rows.map(r=>api.coord([coordinate(r),r.lower])),...rows.slice().reverse().map(r=>api.coord([coordinate(r),r.upper]))]},style:{fill:config.color||palette[0],opacity:.15}})});
  }else if(kind==='matrix_heatmap'||kind==='density2d'){
    const matrix=kind==='matrix_heatmap',ys=[...new Set(rows.map(r=>r.group))];
    if(matrix)option.yAxis={type:'category',name:config.group,data:ys.map(v=>String(v??'(missing)'))};
    const values=rows.map(r=>r.value).filter(v=>v!=null);option.visualMap={min:Math.min(0,...values),max:Math.max(...values,1),dimension:4,calculable:true,orient:'horizontal',bottom:0,left:'center',itemWidth:10,itemHeight:110,padding:2,textGap:4,inRange:{color:['#eff3ff','#6c5ce7','#281279']}};delete option.legend;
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
      return {type:'rect',shape:{x,y,width:Math.max(1,width),height:Math.max(1,height)},style:{fill:api.visual('color'),stroke:'#ffffff',lineWidth:.5}};
    },encode:{x:[0,1],y:[2,3]},data:rows.map((r,i)=>item(r,i,matrix?[coordinate(r)-(axis==='category'?.5:0),(axis==='category'?coordinate(r)+.5:r.x_end>r.x?r.x_end:r.x+step),ys.indexOf(r.group)-.5,ys.indexOf(r.group)+.5,r.value]:[r.x,r.x_end,r.y,r.y_end,r.value]))}];
  }else if(kind==='violin'||kind==='box'){
    const format=(r:any)=>p.group_axis_type==='time'?date(r.x):String(r.label);
    option.xAxis={type:'category',data:rows.map(format)};
    if(kind==='box')option.series=[{type:'boxplot',data:rows.map((r,i)=>item(r,i,r.values))},{type:'scatter',name:'Outliers',symbolSize:5,data:rows.flatMap((r,i)=>(r.outliers||[]).map((v:number)=>item({...r,value:v},i,[i,v])))}];
    else option.series=[{type:'custom',encode:{x:0,y:[1,2]},renderItem:(params:any,api:any)=>{
      const row=rows[params.dataIndex],max=Math.max(...row.density.map((d:number[])=>d[1]));
      const middle=api.coord([params.dataIndex,row.median])[0],width=Math.abs(api.size([1,0])[0])*.42;
      const half=row.density.map((d:number[])=>[middle+width*d[1]/max,api.coord([params.dataIndex,d[0]])[1]]);
      const other=[...row.density].reverse().map((d:number[])=>[middle-width*d[1]/max,api.coord([params.dataIndex,d[0]])[1]]);
      return {type:'polygon',shape:{points:[...half,...other]},style:{fill:config.color||palette[0],opacity:.65,stroke:config.color||palette[0]}};
    },data:rows.map((r,i)=>item({...r,value:r.median},i,[i,r.density[0][0],r.density.at(-1)[0]]))}];
  }else if(kind==='sankey'){
    delete option.xAxis;delete option.yAxis;delete option.grid;delete option.legend;
    option.series=[{type:'sankey',data:p.nodes,links:rows.map((r,i)=>({...r,linkedSelection:p.selections?.[i],meta:{Source:r.source,Target:r.target,Value:r.value}})),emphasis:{focus:'adjacency'},lineStyle:{color:'source',curveness:.5}}];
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
  }else if(kind==='scatter'||kind==='bubble'){
    if(interactive)option.brush={toolbox:['rect','clear'],xAxisIndex:0,yAxisIndex:0,brushMode:'single'};
    option.series=groups.map(group=>({type:'scatter',name:String(group),symbolSize:kind==='bubble'?(v:number[])=>Math.max(4,Math.min(36,Math.sqrt(v[2]||1)*3)):7,data:rows.flatMap((r,i)=>r.group===group?[{...item(r,i,[r.x,r.y,r.size]),meta:{[config.x||'X']:axis==='time'?date(r.x):r.x,[config.y||'Y']:p.y_axis_type==='time'?date(r.y,p.y_time_zone):r.y,Group:r.group}}]:[])}));
  }
  if(compact&&option.grid&&!Array.isArray(option.grid)){
    option.grid={left:55,right:kind==='combo'||kind==='pareto'?48:20,top:28,bottom:option.visualMap?62:42};
    for(const key of ['xAxis','yAxis']){const axes=Array.isArray(option[key])?option[key]:[option[key]];for(const a of axes)if(a){a.name='';a.splitNumber=3;a.axisLabel={...a.axisLabel,hideOverlap:true};}}
  }
  return option as EChartsOption;
}
function categorical(config:Partial<ChartConfig>,p:ChartResult,option:any,item:(row:any,index:number,value:any)=>any):EChartsOption {
  const rows=p.data as any[],kind=p.kind;
  if(kind==='waterfall'){
    let total=0;const base:number[]=[];
    const values=rows.map((r,i)=>{const v=r.value||0;base.push(v>=0?total:total+v);total+=v;return {...item(r,i,p.x_axis_type&&p.x_axis_type!=='category'?[r.x,Math.abs(v)]:Math.abs(v)),itemStyle:{color:v<0?'#e67b9e':config.color}};});
    option.series=[{type:'bar',stack:'total',silent:true,itemStyle:{color:'transparent'},data:base.map((v,i)=>p.x_axis_type&&p.x_axis_type!=='category'?[rows[i].x,v]:v)},{type:'bar',stack:'total',data:values}];return option;
  }
  delete option.xAxis;delete option.yAxis;delete option.grid;
  const data=rows.map((r,i)=>({...item(r,i,r.value),name:String(r.label??'(missing)')}));
  if(kind==='radar'){
    option.radar={indicator:data.map(d=>({name:d.name,max:Math.max(1,...rows.map(r=>r.value))*1.1}))};option.series=[{type:'radar',data:[{value:rows.map(r=>r.value)}]}];
  }else option.series=[{type:kind==='donut'?'pie':kind,data,...(kind==='donut'?{radius:['45%','75%']}:{})}];
  return option;
}
