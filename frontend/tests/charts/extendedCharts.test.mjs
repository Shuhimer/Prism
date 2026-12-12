import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
import * as echarts from 'echarts';
const source=await readFile(new URL('../../src/features/charts/extendedOptions.ts',import.meta.url),'utf8');
const scale='data:text/javascript;base64,'+Buffer.from(ts.transpileModule(await readFile(new URL('../../src/features/charts/coordinateScale.ts',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText).toString('base64');
const js=ts.transpileModule(source.replace("'./coordinateScale'",JSON.stringify(scale)),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {extendedOptions}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
echarts.registerMap('prism-world',JSON.parse(await readFile(new URL('../../src/assets/maps/world.json',import.meta.url),'utf8')));
const selection={conditions:[{column:'x',operator:'range',lower:0,upper:1,upper_inclusive:false}]};
const configs=['grouped','percent_stacked','stacked_area','multi_line','combo','matrix_heatmap','density2d','violin','kde','interval','pareto','bullet','sankey','sunburst','calendar','parallel','scatter_matrix','geo'];
for(const kind of configs)test(`${kind} renders and exports nonempty SVG`,()=>{
  const timestamp=Date.UTC(2025,0,1);
  const data=[{x:0,x_end:1,y:2,y_end:3,label:'A',value:2,group:'A',lower:1,upper:3,secondary:4,target:3,cumulative:100,values:[timestamp,2],density:[[0,.1],[1,.7],[2,.1]],median:1,size:2,date:'2025-01-01'}];
  if(kind==='sankey')Object.assign(data[0],{source:'A',target:'B'});
  if(kind==='sunburst')Object.assign(data[0],{name:'A',linkedSelection:selection,children:[{name:'B',value:2}]});
  const option=extendedOptions({kind,x:'x',y:'y',group:'group',secondary_y:'second'},{kind,data,extended:true,x_axis_type:['density2d','kde','geo'].includes(kind)?'value':'category',selections:[selection],nodes:[{name:'A'},{name:'B'}],years:['2025'],dimensions:[{name:'time',type:'time'},{name:'value',type:'value'}]});
  const chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:900,height:600});
  try{chart.setOption(option);const svg=chart.renderToSVGString();assert.ok(svg.length>1000);assert.doesNotMatch(svg,/NaN|undefined/);assert.ok(option.series.length);}finally{chart.dispose();}
});
test('temporal bucket tooltip, time Y and brush preserve range selection',()=>{
  const time=Date.UTC(2025,0,1);
  const option=extendedOptions({kind:'scatter',x:'date',y:'other'},{kind:'scatter',data:[{x:time,y:time,group:'A',size:1}],selections:[selection],x_axis_type:'time',y_axis_type:'time',time_zone:'Asia/Seoul'},true);
  assert.equal(option.xAxis.type,'time');assert.equal(option.yAxis.type,'time');assert.ok(option.brush);
  assert.equal(option.series[0].data[0].linkedSelection,selection);
  assert.match(option.tooltip.formatter({data:option.series[0].data[0]}),/09:00/);
});
test('categorical matrix cells center on ordinal positions without fractional rounding',()=>{
 const option=extendedOptions({kind:'matrix_heatmap',x:'x',y:'y',group:'g'},{kind:'matrix_heatmap',data:[{x:'A',group:'G',value:3}],x_axis_type:'category'});
 const datum=option.series[0].data[0].value;
 const shape=option.series[0].renderItem({}, {value:i=>datum[i],coord:([x,y])=>[100+Math.round(x)*80,100+Math.round(y)*40],size:([x,y])=>[x*80,y*40],visual:()=> 'purple'}).shape;
 assert.deepEqual(shape,{x:60,y:80,width:80,height:40});
});
test('waterfall preserves continuous time positions and negative cumulative baselines',()=>{
 const start=Date.UTC(2025,0,1),end=start+864000000;
 const option=extendedOptions({kind:'waterfall',x:'time',y:'change'},{kind:'waterfall',x_axis_type:'time',data:[{x:start,value:5},{x:end,value:-2}]});
 assert.equal(option.xAxis.type,'time');
 assert.deepEqual(option.series[0].data,[[start,0],[end,3]]);
 assert.deepEqual(option.series[1].data.map(d=>d.value),[[start,5],[end,2]]);
});

test('time ticks wrap compactly while tooltips retain full zoned timestamps',()=>{
  const x=Date.UTC(2026,9,15,13,52,4,123);
  const p={kind:'scatter',extended:true,x_axis_type:'time',time_unit:'raw',time_zone:'Asia/Seoul',data:[{x,y:2,value:2,group:'A'}],selections:[selection]};
  const option=extendedOptions({kind:'scatter',x:'when',y:'value'},p);
  const tick=option.xAxis.axisLabel.formatter(x);
  assert.match(tick,/15\/10\/2026\n22:52:04\.123/);
  assert.match(option.tooltip.formatter({data:option.series[0].data[0]}),/15 Oct 2026, 22:52:04\.123/);
  assert.deepEqual(option.series[0].data[0].linkedSelection,selection);
  const monthly=extendedOptions({kind:'scatter',x:'when',y:'value'},{...p,time_unit:'month'});
  assert.equal(monthly.xAxis.axisLabel.formatter(x),'10/2026');
});

test('time ticks omit midnight noise and retain meaningful clock precision',()=>{
 const tick=(time,zone='UTC')=>extendedOptions({kind:'scatter',x:'time',y:'value'},{kind:'scatter',x_axis_type:'time',time_unit:'raw',time_zone:zone,data:[{x:time,y:1,group:'A',size:1}]}).xAxis.axisLabel.formatter(time);
 const midnight=Date.UTC(2026,0,1);
 assert.doesNotMatch(tick(midnight),/00:00/);
 assert.match(tick(midnight,'Asia/Seoul'),/09:00/);
 assert.doesNotMatch(tick(midnight,'Asia/Seoul'),/\.000/);
 assert.match(tick(midnight+123),/00:00:00\.123/);
 assert.match(tick(midnight+17000),/00:00:17/);
});
test('native point tooltip preserves a coordinate named Group instead of overwriting it with the series label',()=>{const option=extendedOptions({kind:'scatter',x:'Group',y:'Measurement'},{kind:'scatter',x_axis_type:'value',data:[{x:2,y:3,size:1,group:'Cohort A'}]});const tooltip=option.tooltip.formatter({data:option.series[0].data[0]});assert.match(tooltip,/X · Group: 2/);assert.match(tooltip,/Y · Measurement: 3/);assert.match(tooltip,/Series group: Cohort A/);});
test('native temporal point coordinates stay epochs and time axes retain their declared IANA formatter',()=>{const start=Date.UTC(2025,0,1),option=extendedOptions({kind:'bubble',x:'start',y:'finish'},{kind:'bubble',x_axis_type:'time',y_axis_type:'time',time_zone:'Asia/Seoul',y_time_zone:'UTC',data:[{x:start,y:start+86400000,size:1,group:'A'}]},false,true);assert.equal(option.xAxis.type,'time');assert.equal(option.yAxis.type,'time');assert.deepEqual(option.series[0].data[0].value.slice(0,2),[start,start+86400000]);assert.match(option.xAxis.name,/Asia\/Seoul/);assert.match(option.yAxis.name,/UTC/);assert.match(option.tooltip.formatter({data:option.series[0].data[0]}),/09:00/);});

test('grouped categorical construction reads rows linearly and keeps original selection indices',()=>{
 let reads=0;
 const rows=Array.from({length:8000},(_,i)=>new Proxy({x:i%200,label:'Category '+i%200,group:'Group '+Math.floor(i/200),value:i},{get(row,key){if(key==='x')reads++;return row[key];}}));
 const option=extendedOptions({kind:'grouped',x:'x',y:'value'},{kind:'grouped',extended:true,x_axis_type:'category',data:rows,selections:rows.map((_,i)=>({conditions:[{column:'id',operator:'in',values:[String(i)]}]}))});
 assert.equal(option.series.length,40);assert.equal(option.series[0].data.length,200);
 assert.equal(option.series[39].data[199].sourceRow.value,7999);
 assert.equal(option.series[39].data[199].linkedSelection.conditions[0].values[0],'7999');
 assert.ok(reads<rows.length*30,`Unexpected repeated scanning: ${reads} x reads`);
 const duplicate=extendedOptions({kind:'grouped'},{kind:'grouped',data:[{x:1,label:'first',group:'A',value:2},{x:1,label:'second',group:'A',value:99},{x:2,label:'last',group:'B',value:4}]});
 assert.equal(duplicate.series[0].data[0].sourceRow.value,2);assert.equal(duplicate.series[0].data[1].value[1],null);
});

test('time-series metadata and ticks reuse timezone formatters',()=>{
 const Native=Intl.DateTimeFormat;let constructed=0;
 Intl.DateTimeFormat=class extends Native {constructor(...args){super(...args);constructed++;}};
 try {
  const start=Date.UTC(2026,0,1,1,2,3,456),rows=Array.from({length:2000},(_,i)=>({x:start+i*1000,value:i,group:'A'}));
  const option=extendedOptions({kind:'multi_line',x:'time',y:'value'},{kind:'multi_line',x_axis_type:'time',time_zone:'Asia/Seoul',time_unit:'raw',data:rows});
  assert.equal(option.series[0].data.length,2000);
  assert.equal(option.series[0].data[0].meta.time,new Native('en-GB',{timeZone:'Asia/Seoul',year:'numeric',month:'short',day:'2-digit',hour:'2-digit',minute:'2-digit',second:'2-digit',fractionalSecondDigits:3}).format(start));
  for(let i=0;i<100;i++)option.xAxis.axisLabel.formatter(start+i*1000);
  assert.ok(constructed<=4,`${constructed} formatters for 2000 data rows and 100 ticks`);
 }finally{Intl.DateTimeFormat=Native;}
});

test('extended point groups do not rescan all data for every series',()=>{
 let reads=0;const rows=Array.from({length:10000},(_,i)=>new Proxy({x:i,y:i%23,group:'G'+i%100},{get(row,key){if(key==='group')reads++;return row[key];}}));
 const option=extendedOptions({kind:'scatter',x:'x',y:'y'},{kind:'scatter',extended:true,x_axis_type:'value',data:rows});
 assert.equal(option.series.length,100);assert.equal(option.series.reduce((n,s)=>n+s.data.length,0),10000);
 assert.ok(reads<100000,`${reads} group reads`);
});

test('extended points retain missing groups under their default series',()=>{
 const option=extendedOptions({kind:'scatter'},{kind:'scatter',x_axis_type:'value',y_label:'Amount',data:[
  {x:1,y:2},{x:2,y:3,group:'A'},{x:3,y:4,group:null},{x:4,y:5,group:NaN},
 ]});
 assert.deepEqual(option.series.map(series=>[series.name,series.data.map(point=>point.value[0])]),[
  ['Amount',[1,3]],['A',[2]],['NaN',[4]],
 ]);
 assert.match(option.tooltip.formatter({data:option.series[0].data[1]}),/Series group: Amount/);
});

test('temporal scatter formats point dates on hover and reuses the formatter',()=>{
 const Native=Intl.DateTimeFormat;
 let constructed=0,formatted=0;
 Intl.DateTimeFormat=class extends Native {
  constructor(...args){super(...args);constructed++;}
  get format(){return value=>{formatted++;return super.format(value);};}
 };
 try {
  const start=Date.UTC(2026,0,1);
  const rows=Array.from({length:10000},(_,i)=>({x:start+i*1000,y:i,group:'G'+i%10}));
  const option=extendedOptions({kind:'scatter',x:'time',y:'value'},{kind:'scatter',x_axis_type:'time',time_zone:'Asia/Seoul',time_unit:'raw',data:rows});
  assert.equal(constructed,0);
  assert.equal(formatted,0);
  for(const point of option.series[0].data.slice(0,10))option.tooltip.formatter({data:point});
  assert.equal(constructed,1);
  assert.equal(formatted,10);
 }finally{Intl.DateTimeFormat=Native;}
});

test('interval envelope leaves the time axis within the observed period',()=>{
  const start=Date.UTC(2025,0,1),end=Date.UTC(2025,1,1);
  const data=[start,end].map(x=>({x,value:12,lower:10,upper:14}));
  const option=extendedOptions({kind:'interval',x:'time',y:'mean'},{kind:'interval',x_axis_type:'time',data});
  const chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:500,height:350});
  try{
    chart.setOption(option);
    const [min,max]=chart.getModel().getComponent('xAxis').axis.scale.getExtent();
    assert.ok(min>start-(end-start) && min<=start && max>=end && max<end+(end-start));
  }finally{chart.dispose();}
});
