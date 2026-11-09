import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import ts from 'typescript';
import * as echarts from 'echarts';
const networkURL='data:text/javascript;base64,'+Buffer.from(ts.transpileModule(await readFile(new URL('../../src/features/charts/networkOptions.ts',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText).toString('base64');
const missingnessOptionsURL='data:text/javascript;base64,'+Buffer.from(ts.transpileModule(await readFile(new URL('../../src/features/charts/missingnessOptions.ts',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText).toString('base64');
const diagnosticOptionsURL='data:text/javascript;base64,'+Buffer.from(ts.transpileModule(await readFile(new URL('../../src/features/charts/diagnosticOptions.ts',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText).toString('base64');
const source = await readFile(new URL('../../src/features/charts/chartOptions.ts', import.meta.url), 'utf8');
const extended=ts.transpileModule(await readFile(new URL('../../src/features/charts/extendedOptions.ts',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const scaleURL='data:text/javascript;base64,'+Buffer.from(ts.transpileModule(await readFile(new URL('../../src/features/charts/coordinateScale.ts',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText).toString('base64');
const js = ts.transpileModule(source.replace("'./missingnessOptions'",JSON.stringify(missingnessOptionsURL)).replace("'./diagnosticOptions'",JSON.stringify(diagnosticOptionsURL)).replace("'./networkOptions'",JSON.stringify(networkURL)).replace("'./coordinateScale'",JSON.stringify(scaleURL)).replace("'./extendedOptions'", `'data:text/javascript;base64,${Buffer.from(extended).toString('base64')}'`), { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText;
const { chartOption,solidTextColor,candleTime } = await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
const start = Date.UTC(2025, 0, 1);
const times = [start, start + 86400000, start + 9 * 86400000];
for (const kind of ['scatter', 'bubble', 'line', 'area', 'bar', 'horizontal']) {
  test(`${kind} uses elapsed time and preserves selections and export`, () => {
    const selections = times.map(x => ({ conditions: [{ column: 'time', operator: 'range', lower: x, upper: x }] }));
    const option = chartOption({ kind, x: 'time', y: 'value' }, { x_axis_type: 'time', data: times.map((x, i) => ({ x, y: i + 1, value: i + 1, label: String(x), group: 'A', size: 1 })), selections }, true);
    assert.equal(option.useUTC, true);
    assert.equal((kind === 'horizontal' ? option.yAxis : option.xAxis).type, 'time');
    assert.deepEqual(option.series[0].data[1].linkedSelection, selections[1]);
    const chart = echarts.init(null, null, { renderer: 'svg', ssr: true, width: 900, height: 500 });
    try {
      chart.setOption(option);
      const pixels = times.map((x, i) => chart.convertToPixel({ seriesIndex: 0 }, kind === 'horizontal' ? [i + 1, x] : [x, i + 1])[kind === 'horizontal' ? 1 : 0]);
      assert.ok(Math.abs((pixels[2] - pixels[1]) / (pixels[1] - pixels[0]) - 8) < 1e-8);
      assert.match(chart.renderToSVGString(), /2025/);
      if (['scatter', 'bubble'].includes(kind)) {
        const tooltip = chart.getModel().getSeriesByIndex(0).formatTooltip(0, false);
        assert.equal(tooltip.blocks.find(block => block.name === 'time').valueType, 'time');
      }
    } finally { chart.dispose(); }
  });
}
test('numeric and categorical lines remain distinct without invented smoothing', () => {
  for (const type of ['value', 'category']) {
    const option = chartOption({ kind: 'line', x: 'x', y: 'y' }, { x_axis_type: type, data: [{ label: '10', x: 10, value: 3 }] });
    assert.equal(option.xAxis.type, type);
    assert.equal(option.series[0].smooth, false);
    assert.deepEqual(option.series[0].data[0].value, type === 'value' ? [10, 3] : 3);
  }
});

test('ECDF preserves step semantics and analytical axis labels', () => {
  const option = chartOption({ kind: 'line', x: 'wrong', y: 'wrong' }, { kind:'line', x_axis_type:'value', step:'end', x_label:'observation', y_label:'cumulative probability', data:[{x:1,value:.5},{x:3,value:1}] });
  assert.equal(option.series[0].step,'end');
  assert.equal(option.series[0].name,'cumulative probability');
  assert.equal(option.xAxis.name,'observation');
  assert.deepEqual(option.series[0].data.map(point=>point.value),[[1,.5],[3,1]]);
});

test('stacked grouping preserves first-match values, category order and linked selections', () => {
  const data = [
    { label: 'a|b', group: 'c', value: 7 },
    { label: 'a', group: 'b|c', value: 2 },
    { label: 'a|b', group: 'c', value: 99 },
    { label: 'a', group: 'c', value: null },
  ];
  const selections = data.map((_, index) => ({ label: `selection-${index}`, conditions: [] }));
  const option = chartOption({ kind: 'stacked', x: 'category', y: 'value' }, { data, selections });
  assert.deepEqual(option.xAxis.data, ['a|b', 'a']);
  assert.deepEqual(option.series.map(series => series.name), ['c', 'b|c']);
  assert.deepEqual(option.series.map(series => series.data.map(point => point.value)), [[7, 0], [0, 2]]);
  assert.equal(option.series[0].data[0].linkedSelection, selections[0]);
  assert.equal(option.series[0].data[1].linkedSelection, selections[3]);
  assert.equal(option.series[1].data[0].linkedSelection, undefined);
});

test('scatter grouping keeps source order, source selections, bubble scale and injected labels', () => {
  const data = [{ x: 1, y: 3, group: 'B', size: 4 }, { x: 2, y: 8, group: 'A', size: 16 }, { x: 3, y: 9, group: 'B', size: 0 }];
  const selections = data.map((_, index) => ({ label: `point-${index}`, conditions: [] }));
  const option = chartOption({ kind: 'bubble', x: 'x', y: 'y' }, { data, selections }, false, false, { size: '크기', outliers: '이상치' });
  assert.deepEqual(option.series.map(series => series.name), ['B', 'A']);
  assert.deepEqual(option.series[0].data.map(point => point.value), [[1, 3, 4], [3, 9, 0]]);
  assert.equal(option.series[0].data[1].linkedSelection, selections[2]);
  assert.equal(option.series[0].dimensions[2].name, '크기');
  assert.equal(option.series[0].symbolSize([1, 3, 4]), 25);
  assert.equal(option.series[0].symbolSize([1, 3, 0]), 8);
  assert.deepEqual(data[0], { x: 1, y: 3, group: 'B', size: 4 });
});

test('classification heatmaps use count scale and explicit actual/predicted axes', () => {
  const option = chartOption({kind:'heatmap',x:'x',y:'y'}, {kind:'heatmap',labels:['no','yes'],data:[[0,0,25],[1,0,3]],value_min:0,value_max:25,value_format:'count',x_label:'Predicted class',y_label:'Actual class'});
  assert.equal(option.visualMap.min,0);
  assert.equal(option.visualMap.max,25);
  assert.equal(option.xAxis.name,'Predicted class');
  assert.equal(option.yAxis.name,'Actual class');
  assert.equal(option.series[0].label.formatter({value:[0,0,25]}),'25');
});

test('mobile monthly time axis shows compact month context without changing source dates', () => {
  const dates=Array.from({length:12},(_,month)=>Date.UTC(2026,month,1));
  const option=chartOption({kind:'bar',x:'month',y:'revenue'}, {x_axis_type:'time',data:dates.map(x=>({x,value:120000}))});
  const chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:320,height:350});
  try {chart.setOption(option);const svg=chart.renderToSVGString();assert.match(svg,/2026/);assert.doesNotMatch(svg,/00:00:00\.000/);assert.deepEqual(option.series[0].data.map(item=>item.value[0]),dates);} finally {chart.dispose();}
});

test('change boundaries render between observation steps and survive SVG export', () => {
  const payload={kind:'line',x_axis_type:'value',x_label:'Observation step',y_label:'reading',change_points:[80.5,160.5],data:[{x:1,value:0},{x:80,value:0},{x:81,value:7},{x:160,value:7},{x:161,value:-4},{x:240,value:-4}]};
  const option=chartOption({kind:'line',x:'time',y:'reading'},payload);
  assert.deepEqual(option.series[0].markLine.data,[{xAxis:80.5},{xAxis:160.5}]);
  assert.equal(option.series[0].markLine.silent,true);
  assert.equal(option.xAxis.type,'value');
  const chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:900,height:500});
  try{chart.setOption(option);const svg=chart.renderToSVGString();assert.match(svg,/stroke-dasharray/);assert.ok(!svg.includes('var(--'));}finally{chart.dispose();}
});

test('forecast can fit its numeric horizon without changing zero-based charts', () => {
  const payload={x_axis_type:'value',data:[{x:220,value:3},{x:232,value:4}]};
  for(const fit of [false,true]){
    const option=chartOption({kind:'line',x:'order',y:'prediction'},{...payload,x_axis_scale:fit});
    const chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:900,height:500});
    try{
      chart.setOption(option);
      const first=chart.convertToPixel({seriesIndex:0},[220,3])[0],last=chart.convertToPixel({seriesIndex:0},[232,4])[0];
      assert.ok(fit?last-first>500:last-first<100);
      assert.match(chart.renderToSVGString(),/<svg/);
    }finally{chart.dispose();}
  }
});

test('ECDF preserves groups, prefix selections, mode and actual warning in compact/export',()=>{
 const selections=[{conditions:[]},{conditions:[{column:'amount',operator:'range',upper:2,upper_inclusive:false}]}];
 const payload={kind:'ecdf',x_label:'amount',y_label:'Cumulative proportion (binned approximation)',distribution:{mode:'binned',approximate:true,valid_rows:3,excluded_rows:0,projection_warning:'Unsafe integer projection',group_counts:[{group:null,label:'(missing)',valid_rows:2},{group:'',label:'""',valid_rows:1}]},data:[{x:1,value:0,group:null,synthetic:true},{x:2,value:1,group:null,cumulative_count:2,upper_inclusive:false},{x:2,value:1,group:'',cumulative_count:1,upper_inclusive:true}],selections:[...selections,selections[1]]};
 const option=chartOption({kind:'ecdf',x:'',y:'amount'},payload,true,true);
 assert.equal(option.series.length,2);assert.equal(option.series[0].name,'(missing)');assert.equal(option.series[1].name,'""');
 assert.equal(option.series[0].step,'end');assert.equal(option.series[0].data[0].linkedSelection,undefined);
 assert.deepEqual(option.series[0].data[1].linkedSelection,selections[1]);
 assert.match(option.yAxis.name,/binned approximation/);assert.match(option.xAxis.name,/precision warning/);
 const tooltip=option.tooltip.formatter({data:option.series[0].data[1]});assert.match(tooltip,/2 \/ 2/);assert.match(tooltip,/< 2/);assert.match(tooltip,/Unsafe integer/);
 const chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:420,height:300});
 try{chart.setOption(option);const svg=chart.renderToSVGString();assert.match(svg,/binned approximation/);assert.match(svg,/precision warning/);}finally{chart.dispose();}
});
test('rectangular categorical heatmaps preserve independent axes and symmetric fallback',()=>{
 const result={data:[[0,0,4],[2,1,8]],x_labels:['a','b','c'],y_labels:['yes','no'],x_name:'channel',y_name:'outcome',value_format:'count',value_min:0,value_max:8};
 const option=chartOption({kind:'heatmap',x:'',y:''},result);
 assert.equal(option.visualMap.min,0);assert.equal(option.visualMap.max,8);assert.deepEqual(option.visualMap.inRange.color,['#eff3ff','#6c5ce7','#281279']);assert.equal(option.series[0].label.formatter({value:[2,1,8]}),'8');
 assert.deepEqual(option.xAxis.data,['a','b','c']);assert.deepEqual(option.yAxis.data,['yes','no']);
 assert.match(option.tooltip.formatter({value:[2,1,8]}),/channel: c/);
 const legacy=chartOption({kind:'heatmap',x:'',y:''},{labels:['a','b'],data:[]});
 assert.deepEqual(legacy.xAxis.data,legacy.yAxis.data);
});

test('dumbbell normalizes extreme finite domains and retains raw endpoints and overflow status',()=>{
 const selection={conditions:[{column:'category',operator:'in',values:['a']}]};
 const payload={data:[{label:'a',x:'a',value:-1.7e308,secondary:1.7e308,delta:null,delta_status:'overflow',count:2,excluded_rows:1}],selections:[selection],comparison:{valid_rows:2,excluded_rows:1},y_label:'before',secondary_label:'after'};
 const option=chartOption({kind:'dumbbell',x:'category',y:'before',secondary_y:'after'},payload,true,true);
 assert.equal(option.xAxis.min,-1);assert.equal(option.xAxis.max,1);assert.equal(option.series[1].symbol,'circle');assert.equal(option.series[2].symbol,'rect');
 assert.deepEqual(option.series[1].data[0].value,[-1,0]);assert.deepEqual(option.series[2].data[0].value,[1,0]);
 assert.deepEqual(option.series[2].data[0].linkedSelection,selection);
 assert.match(option.tooltip.formatter({data:option.series[2].data[0]}),/Difference exceeds numeric range/);
 assert.match(option.tooltip.formatter({data:option.series[2].data[0]}),/-1.7e\+308/);
 const chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:650,height:360});
 try{chart.setOption(option);const svg=chart.renderToSVGString();assert.doesNotMatch(svg,/NaN|Infinity/);assert.match(svg,/Difference exceeds/);}finally{chart.dispose();}
});

test('mosaic renders true positive areas, skips zero tiles and retains native intersection selections',()=>{
 const rows=[{label:'A',group:'x',x0:0,x1:.6,y0:0,y1:1,count:6,row_total:6,column_total:7,joint_fraction:.6,row_fraction:1,column_fraction:6/7,zero_area:false},{label:'A',group:'y',x0:0,x1:.6,y0:1,y1:1,count:0,row_total:6,column_total:3,joint_fraction:0,row_fraction:0,column_fraction:0,zero_area:true},{label:'B',group:'x',x0:.6,x1:1,y0:0,y1:.25,count:1,row_total:4,column_total:7,joint_fraction:.1,row_fraction:.25,column_fraction:1/7,zero_area:false},{label:'B',group:'y',x0:.6,x1:1,y0:.25,y1:1,count:3,row_total:4,column_total:3,joint_fraction:.3,row_fraction:.75,column_fraction:1,zero_area:false}];
 const selections=rows.map(row=>({conditions:[{column:'first',operator:'in',values:[row.label]},{column:'second',operator:'in',values:[row.group]}]}));
 const option=chartOption({kind:'mosaic',x:'first',y:''},{data:rows,selections,mosaic:{valid_rows:10,excluded_rows:2},x_label:'first',y_label:'second'},true,true);
 assert.equal(option.series[0].data.length,2);assert.equal(option.series[1].data.length,1);
 const item=option.series[0].data[0];const tile=option.series[0].renderItem({dataIndex:0},{value:index=>item.value[index],coord:([x,y])=>[x*1000,y*500]});const text=tile.children.find(child=>child.type==='text');assert.ok(text.style.width<=590);assert.equal(text.style.overflow,'truncate');assert.equal(text.style.fill,solidTextColor(option.color[0]));assert.equal(text.style.stroke,undefined);
 assert.deepEqual(option.series[1].data[0].linkedSelection,selections[3]);
 assert.match(option.tooltip.formatter({data:option.series[1].data[0]}),/30.00% \(3\/10\)/);
 const chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:650,height:360});
 try{chart.setOption(option);const svg=chart.renderToSVGString();assert.doesNotMatch(svg,/NaN|Infinity/);assert.match(svg,/first/);assert.match(svg,/second/);}finally{chart.dispose();}
});

test('default grouped palettes never repeat primary and solid tile text meets contrast',()=>{
 const rows=[{label:'A',group:'x',x0:0,x1:1,y0:0,y1:.5,count:1,zero_area:false},{label:'A',group:'y',x0:0,x1:1,y0:.5,y1:1,count:1,zero_area:false}];
 for(const color of [undefined,'','#38b9a0']){
  for(const kind of ['mosaic','ecdf']){const option=chartOption({kind,x:'first',y:'amount',color},{data:rows,mosaic:{valid_rows:2}});assert.notEqual(option.color[0],option.color[1]);}
 }
 const linear=value=>value<=.04045?value/12.92:((value+.055)/1.055)**2.4;
 const luminance=hex=>[.2126,.7152,.0722].reduce((sum,w,i)=>sum+w*linear(parseInt(hex.slice(1+i*2,3+i*2),16)/255),0);
 for(const fill of ['#6c5ce7','#38b9a0','#f2ad58','#68a6f1','#e67b9e','#8b9aaf','#9b79d2','#ffffff','#000000','#abcdef']){const fg=solidTextColor(fill),a=luminance(fill),b=luminance(fg);assert.ok((Math.max(a,b)+.05)/(Math.min(a,b)+.05)>=4.5,fill);}
 assert.equal(solidTextColor('#f80'),'#000000');
});

test('native OHLC preserves elapsed-time gaps, finite price geometry and native direction',()=>{
 const rows=times.map((x,i)=>({x,label:'UTC source label',open:2+i,close:3+i,low:1+i,high:4+i,direction:'up'}));
 const selections=rows.map(row=>({conditions:[{column:'t',operator:'range',lower:row.x,upper:row.x}]}));
 const option=chartOption({kind:'candlestick',x:'t',y:'open'},{data:rows,selections,x_label:'t',ohlc:{time_zone:'Asia/Seoul',valid_rows:10,displayed_rows:3,older_valid_rows:7}},true,true);
 assert.equal(option.series[0].type,'candlestick');assert.equal(option.xAxis.name,'t (Asia/Seoul)');assert.deepEqual(option.series[0].data[1].linkedSelection,selections[1]);
 assert.match(option.tooltip.formatter({data:option.series[0].data[0]}),/09:00:00/);assert.match(option.yAxis.name,/3\/10/);
 const chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:800,height:400});
 try{chart.setOption(option);const pixels=times.map(x=>chart.convertToPixel({xAxisIndex:0},x));assert.ok(Math.abs((pixels[2]-pixels[1])/(pixels[1]-pixels[0])-8)<1e-8);assert.doesNotMatch(chart.renderToSVGString(),/NaN|Infinity/);}finally{chart.dispose();}
 const extreme=chartOption({kind:'candlestick',x:'t',y:'open'},{data:[{x:times[0],open:-1e308,close:1e308,low:-1.7e308,high:1.7e308,direction:'up'}],ohlc:{time_zone:'UTC',valid_rows:1,displayed_rows:1,older_valid_rows:0}});
 assert.equal(extreme.yAxis.min,-1);assert.equal(extreme.yAxis.max,1);assert.ok(extreme.series[0].data[0].value.slice(1).every(Number.isFinite));
 const collapsed=chartOption({kind:'candlestick',x:'t',y:'open'},{data:[{x:times[0],open:1,close:1,low:1,high:1,direction:'up'}]});assert.equal(collapsed.series[1].data[0].symbolRotate,0);assert.equal(collapsed.series[0].data[0].itemStyle.color,'transparent');
});
test('OHLC clocks honor selected IANA zones, DST offsets, microseconds and DATE UTC policy',()=>{
 const epoch=Date.UTC(2026,0,1);
 assert.match(candleTime(epoch,'UTC'),/00:00:00.000 GMT/);assert.match(candleTime(epoch,'Asia/Seoul'),/09:00:00.000 GMT\+9/);
 assert.match(candleTime(epoch+.5,'UTC'),/00:00:00.000500/);
 assert.match(candleTime(Date.UTC(2026,10,1,5,30),'America/New_York'),/01:30:00.000 GMT-4/);
 assert.match(candleTime(Date.UTC(2026,10,1,6,30),'America/New_York'),/01:30:00.000 GMT-5/);
 const date=chartOption({kind:'candlestick',x:'date',y:'open',time_zone:'America/New_York'},{data:[],x_label:'date',ohlc:{time_zone:'UTC',valid_rows:0,displayed_rows:0,older_valid_rows:0}});assert.equal(date.xAxis.name,'date (UTC)');assert.match(date.xAxis.axisLabel.formatter(epoch),/^2026-01-01$/);
});
test('standardized one-feature mixture plots hide synthetic Y and explain fitted membership',()=>{
 const payload={kind:'scatter',projection_features:['value'],coordinate_space:'standardized selected complete rows',x_label:'value (standardized)',y_label:'Observation strip',data:[{x:-1,y:0,group:'Component 1',max_responsibility:1,entropy:0,size:1},{x:1,y:0,group:'Component 1',max_responsibility:1,entropy:0,size:1}]};
 const option=chartOption({kind:'scatter',x:'value',y:''},payload);
 assert.equal(option.yAxis.axisLabel.show,false);assert.match(option.tooltip.formatter({data:option.series[0].data[0]}),/Fitted model allocation, not class confidence/);assert.match(option.tooltip.formatter({data:option.series[0].data[0]}),/100.00%/);
 const chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:650,height:350});try{chart.setOption(option);assert.doesNotMatch(chart.renderToSVGString(),/NaN|Infinity/);}finally{chart.dispose();}
});

test('ECDF engineering coordinates render extreme, tiny and constant-MAX measurements without changing clicks',()=>{
 for(const values of [[-1e308,0,1e308],[-1e-308,1e-308],[Number.MAX_VALUE,Number.MAX_VALUE]]){
  const selections=values.map(value=>({conditions:[{column:'amount',operator:'range',upper:value}]}));
  const payload={kind:'ecdf',data:values.map((x,i)=>({x,value:(i+1)/values.length,group:'A',cumulative_count:i+1})),selections,distribution:{mode:'exact',approximate:false,valid_rows:values.length,excluded_rows:0}};
  const option=chartOption({kind:'ecdf',x:'',y:'amount'},payload,true,true);
  assert.ok(Number.isFinite(option.xAxis.min));assert.ok(Number.isFinite(option.xAxis.max));assert.ok(option.xAxis.max>option.xAxis.min);
  assert.deepEqual(option.series[0].data[0].linkedSelection,selections[0]);assert.match(option.tooltip.formatter({data:option.series[0].data[0]}),new RegExp(String(values[0]).replace(/[.*+?^${}()|[\]\\]/g,'\\$&')));
  const chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:650,height:340});try{chart.setOption(option);assert.doesNotMatch(chart.renderToSVGString(),/NaN|Infinity/);}finally{chart.dispose();}
 }
 const thinned=chartOption({kind:'ecdf',x:'',y:'amount'},{data:[],distribution:{mode:'thinned',approximate:true}});assert.match(thinned.yAxis.name,/display-thinned/);assert.doesNotMatch(thinned.yAxis.name,/binned/);
});
test('Bland–Altman reference coordinates preserve engineering scale and original paired click',()=>{
 const selection={conditions:[{column:'a',operator:'range',lower:1e308,upper:1e308},{column:'b',operator:'range',lower:-1e308,upper:-1e308}]};
 const payload={data:[{x:0,y:-2,a:1e308,b:-1e308,mean:0,difference:null,mean_text:'0',difference_text:'-2e308',difference_status:'overflow'}],selections:[selection],agreement:{x_coordinate_scale:1e308,y_coordinate_scale:1e308,bias_coordinate:-2,lower_coordinate:-3,upper_coordinate:-1,bias:null,bias_text:'-2e308',lower_text:'-3e308',upper_text:'-1e308'}};
 const option=chartOption({kind:'bland_altman',x:'a',y:'b'},payload,true,true);
 assert.equal(option.series[0].markLine.data.length,3);assert.deepEqual(option.series[0].data[0].linkedSelection,selection);assert.match(option.tooltip.formatter({data:option.series[0].data[0]}),/-2e308/);assert.match(option.yAxis.name,/1e\+308/);
 const chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:700,height:400});try{chart.setOption(option);assert.doesNotMatch(chart.renderToSVGString(),/NaN|Infinity/);assert.match(chart.renderToSVGString(),/Bias/);}finally{chart.dispose();}
});

test('compact standardized mixture keeps a usable plotting grid at a 190px canvas',()=>{
 const payload={coordinate_space:'standardized selected complete rows',projection_features:['x','y'],data:[{x:-1,y:-1,group:'A',size:1,max_responsibility:.9},{x:1,y:1,group:'B',size:1,max_responsibility:.9}]};
 const option=chartOption({kind:'scatter',x:'x',y:'y'},payload,false,true);
 const chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:360,height:190});try{chart.setOption(option);assert.ok(chart.getModel().getComponent('grid').coordinateSystem.getRect().height>=100);assert.match(chart.renderToSVGString(),/>A<|>B</);assert.doesNotMatch(chart.renderToSVGString(),/NaN|Infinity/);}finally{chart.dispose();}
 const agreement=chartOption({kind:'bland_altman',x:'a',y:'b'},{data:[],agreement:{}});assert.equal(agreement.yAxis.axisLabel.formatter(.8217177857760452),'0.821718');
});

test('bump plots ranks with competition ties, gaps and original period/entity selections',()=>{
 const rows=[{x:1,label:'1',group:'A',rank:1,value_text:'9007199254740993',value_status:'finite',count:2,tie_count:2,participant_count:3},{x:2,label:'2',group:'A',rank:null,missing:true},{x:1,label:'1',group:'B',rank:1,value_text:'9007199254740993',count:2,tie_count:2,participant_count:3},{x:2,label:'2',group:'B',rank:2,value_text:'4',count:2,tie_count:1,participant_count:2}];
 const selections=rows.map(row=>({conditions:[{column:'period',operator:'range',lower:row.x,upper:row.x},{column:'entity',operator:'in',values:[row.group]}]}));
 const option=chartOption({kind:'bump',x:'period',y:'measure'},{data:rows,selections,x_axis_type:'value',bump:{entity_count:3,rank_order:'high'}},true,true);
 assert.equal(option.yAxis.inverse,true);assert.equal(option.yAxis.min,1);assert.equal(option.series[0].connectNulls,false);assert.equal(option.series[0].data[1].value[1],null);assert.deepEqual(option.series[0].data[0].linkedSelection,selections[0]);assert.match(option.tooltip.formatter({data:option.series[0].data[0]}),/9007199254740993/);assert.equal(option.brush,undefined);
 const chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:600,height:300});try{chart.setOption(option);assert.doesNotMatch(chart.renderToSVGString(),/NaN|Infinity/);}finally{chart.dispose();}
});

test('ACF exposes biased diagnostic references without linked lag selections or brushing',()=>{
 const payload={data:[{x:0,lag:0,value:1},{x:1,lag:1,value:-.5}],selections:[],acf:{selected_rows:8,effective_lags:1,reference_band:{lower:-.693,upper:.693},cohort:{cadence:'month',scope_applied:'latest'}}};
 const option=chartOption({kind:'acf',x:'time',y:'amount'},payload,true,true);assert.equal(option.brush,undefined);assert.equal(option.series[0].data[0].linkedSelection,undefined);assert.match(option.yAxis.name,/White-noise reference \(pointwise\)/);assert.match(option.tooltip.formatter({data:option.series[0].data[0]}),/not simultaneous/);assert.doesNotThrow(()=>option.tooltip.formatter({data:{name:'band'}}));
 const chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:400,height:230});try{chart.setOption(option);assert.doesNotMatch(chart.renderToSVGString(),/NaN|Infinity/);assert.ok(chart.getModel().getComponent('grid').coordinateSystem.getRect().height>=100);}finally{chart.dispose();}
});
test('decomposition plots preserve raw extreme text and unsupported edges with coherent engineering units',()=>{
 const payload={kind:'multi_line',extended:true,coordinate_space:'engineering-scaled component values',units:'measurement',display_scale:1e308,data:[{x:0,order_label:'2020-01',group:'Observed',value:1.7,raw_value:1.7e308,value_text:'1.7e308',value_status:'finite'},{x:0,order_label:'2020-01',group:'Trend',value:null,raw_value:null,value_text:null,value_status:'edge'},{x:1,order_label:'2020-02',group:'Observed',value:-1.7,raw_value:-1.7e308,value_text:'-1.7e308',value_status:'finite'},{x:1,order_label:'2020-02',group:'Trend',value:0,raw_value:0,value_text:'0',value_status:'finite'}]};
 const option=chartOption({kind:'multi_line',x:'time',y:'value'},payload,false,true);assert.equal(option.series[1].connectNulls,false);assert.equal(option.series[1].data[0].value[1],null);assert.match(option.tooltip.formatter({data:option.series[0].data[0]}),/2020-01/);assert.match(option.tooltip.formatter({data:option.series[0].data[0]}),/1.7e308/);assert.equal(option.series[0].data[0].linkedSelection,undefined);
 const chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:400,height:230});try{chart.setOption(option);assert.doesNotMatch(chart.renderToSVGString(),/NaN|Infinity/);assert.ok(chart.getModel().getComponent('grid').coordinateSystem.getRect().height>=100);}finally{chart.dispose();}
});

test('Gantt distinguishes native milestones/collapsed positive intervals and retains exact tuple clicks',()=>{
 const start=Date.UTC(2026,0,1),rows=[{lane:0,label:'same',start,end:start,start_native:'2026-01-01 00:00:00',end_native:'2026-01-01 00:00:00',resource:'R1',milestone:true,coordinate_collapsed:false,duration_text:'0 ns',matching_tuple_rows:1},{lane:1,label:'same',start,end:start,start_native:'2026-01-01 00:00:00.000000001',end_native:'2026-01-01 00:00:00.000000002',resource:'R2',milestone:false,coordinate_collapsed:true,duration_text:'1 ns',matching_tuple_rows:2}];
 const selections=rows.map(row=>({conditions:[{column:'start',operator:'in',values:[row.start_native]},{column:'end',operator:'in',values:[row.end_native]},{column:'task',operator:'in',values:[row.label]}]}));
 const option=chartOption({kind:'gantt',x:'start',y:'end'},{data:rows,selections,x_axis_type:'time',gantt:{lane_count:2,resource_column:'resource',collapsed_count:1,time_zone:'UTC'}},true,true);
 assert.equal(option.brush,undefined);assert.notEqual(option.color[0],option.color[1]);assert.deepEqual(option.series[1].data[0].linkedSelection,selections[1]);assert.match(option.tooltip.formatter({data:option.series[1].data[0]}),/000000001/);assert.match(option.tooltip.formatter({data:option.series[1].data[0]}),/1 ns/);assert.match(option.tooltip.formatter({data:option.series[1].data[0]}),/Matching original rows: 2/);
 const render=index=>option.series[index].renderItem({coordSys:{y:0,height:1000}},{value:dimension=>option.series[index].data[0].value[dimension],coord:([x,y])=>[10,y*20+10],size:()=>[1,20]});assert.equal(render(0).shape.points.length,4);assert.equal(render(1).shape.points.length,3);
 const chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:500,height:300});try{chart.setOption(option);assert.doesNotMatch(chart.renderToSVGString(),/NaN|Infinity/);assert.match(chart.renderToSVGString(),/UTC/);}finally{chart.dispose();}
});
test('Gantt lane viewport retains 2000 source intervals instead of a hidden cohort subset',()=>{
 const start=Date.UTC(2026,0,1),rows=Array.from({length:2000},(_,lane)=>({lane,label:'Task '+lane,start:start+lane*1000,end:start+lane*1000+500,resource:null,milestone:false,coordinate_collapsed:false}));
 const option=chartOption({kind:'gantt',x:'start',y:'end'},{data:rows,gantt:{lane_count:2000,resource_column:'',time_zone:'UTC'}},false,true);assert.equal(option.series[0].data.length,2000);assert.equal(option.yAxis.data.length,2000);assert.equal(option.dataZoom.find(zoom=>zoom.yAxisIndex===0).endValue,19);assert.match(option.yAxis.name,/viewport/);
 const chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:400,height:300});try{chart.setOption(option);assert.doesNotMatch(chart.renderToSVGString(),/NaN|Infinity/);}finally{chart.dispose();}
});
test('one-feature standardized hierarchy has no invented Y axis or Y tooltip',()=>{
 const payload={coordinate_space:'standardized selected complete rows',projection_features:['x'],data:[{x:0,y:0,group:'Cluster 1',size:1},{x:1,y:0,group:'Cluster 1',size:1}]};const option=chartOption({kind:'scatter',x:'x',y:''},payload,false,true);assert.equal(option.yAxis.axisLabel.show,false);assert.doesNotMatch(option.tooltip.formatter({data:option.series[0].data[0]}),/Y:/);assert.match(option.tooltip.formatter({data:option.series[0].data[0]}),/Cluster IDs are arbitrary/);
});

test('network draws noncollinear visible loops, separate reciprocal paths and zero-weight edges with native selections only',()=>{
 const nodes=[{id:'n1',label:'1',type:'number',x:1,y:0},{id:'s1',label:'"1"',type:'string',x:-1,y:0}],edges=[{source:'n1',target:'n1',self_loop:true},{source:'n1',target:'s1',reciprocal:true},{source:'s1',target:'n1',reciprocal:true}].map(row=>({...row,source_label:row.source,target_label:row.target,value:0,value_text:'0',value_status:'finite',count:1,width_ratio:0}));
 const selection={conditions:[{column:'from',operator:'in',values:[1]},{column:'to',operator:'in',values:['1']}]},option=chartOption({kind:'network',x:'from',group:'to',y:''},{nodes,data:edges,selections:[selection,selection,selection]},true),api=i=>({value:()=>i,getWidth:()=>400,getHeight:()=>300});
 const loop=option.series[0].renderItem({},api(0)).children[0],a=option.series[0].renderItem({},api(1)).children[0],b=option.series[0].renderItem({},api(2)).children[0];
 assert.notEqual(loop.shape.cpx1,loop.shape.x1);assert.notEqual(loop.shape.cpy1,loop.shape.y1);assert.ok(loop.style.lineWidth>0);assert.notEqual(a.shape.cpy1,b.shape.cpy1);assert.deepEqual(option.series[0].data[0].linkedSelection,selection);assert.equal(option.series[1].data[0].linkedSelection,undefined);assert.equal(option.brush,undefined);
 const chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:400,height:300});try{chart.setOption(option);const svg=chart.renderToSVGString();assert.match(svg,/C/);assert.doesNotMatch(svg,/NaN|Infinity/);}finally{chart.dispose();}
});
test('Gantt time zoom keeps both endpoint dimensions and clips spanning intervals to viewport',()=>{
 const row={start:0,end:100,lane:0,label:'long',resource:null,milestone:false,coordinate_collapsed:false},option=chartOption({kind:'gantt',x:'start',y:'end',group:'task'},{data:[row],gantt:{time_zone:'UTC'}});
 assert.equal(option.dataZoom.find(z=>z.id==='gantt-time-slider').filterMode,'weakFilter');assert.deepEqual(option.series[0].encode.x,[1,2]);
 const shape=option.series[0].renderItem({coordSys:{x:20,width:80,y:0,height:100}},{value:()=>0,coord:([x])=>[x===0?-50:150,50],size:()=>[0,20]}).shape;assert.equal(shape.x,20);assert.equal(shape.width,80);assert.equal(option.series[0].data.length,1);
});
test('normal QQ joins opaque group keys, preserves native tie selections, finite engineering references and no derived brush',()=>{const picks=[{conditions:[{column:'value',operator:'in',values:['native-huge']}]},{conditions:[{column:'value',operator:'in',values:['native-low']}]},{conditions:[]}],data=[{x:-1,y:-1,group_key:'null',label:'(missing)',observed_text:'-1.7e308',rank:1,group_n:6000,tie_count:2},{x:1,y:1,group_key:'literal',label:'"(missing)"',observed_text:'1.7e308',rank:6000,group_n:6000,tie_count:1},{x:0,y:0,group_key:'single',label:'single',observed_text:'0',rank:1,group_n:1,tie_count:1}],qq={valid_rows:12001,excluded_rows:2,thinned:true,y_coordinate_scale:1.7e308,groups:[{group_key:'null',label:'(missing)',valid_rows:6000},{group_key:'literal',label:'"(missing)"',valid_rows:6000},{group_key:'single',label:'single',valid_rows:1}],reference_segments:[{group_key:'null',x0:-.67,x1:.67,y0:-.5,y1:.5},{group_key:'literal',x0:-.67,x1:.67,y0:1,y1:1}]};const option=chartOption({kind:'qq',y:'value',x:''},{data,qq,selections:picks},true);assert.equal(option.series.length,5);assert.deepEqual(option.series[0].data[0].linkedSelection,picks[0]);assert.equal(option.series[3].silent,true);assert.equal(option.brush,undefined);assert.match(option.xAxis.name,/Hazen/);assert.match(option.yAxis.name,/1\.70000e\+308\)\nDisplay-thinned/);assert.match(option.tooltip.formatter({data:option.series[0].data[0]}),/-1.7e308.*\n/);const chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:400,height:300});try{chart.setOption(option);assert.doesNotMatch(chart.renderToSVGString(),/NaN|Infinity/);}finally{chart.dispose();}});
test('density projection retains all many-cluster observations, separate noncolor noise and genuine one-feature strip',()=>{const rows=[{x:0,y:0,group:'Noise',membership_strength:0},...Array.from({length:25},(_,i)=>({x:i/10,y:0,group:'Cluster '+(i+1),membership_strength:.8}))],option=chartOption({kind:'scatter',x:'feature',y:''},{coordinate_space:'standardized selected complete rows',projection_features:['feature'],x_label:'feature (standardized)',data:rows},false,true);assert.equal(option.series.reduce((n,series)=>n+series.data.length,0),26);assert.ok(option.series.length<=22);assert.match(option.series.find(series=>series.name==='Noise').symbol,/^path:\/\//);assert.equal(option.yAxis.axisLabel.show,false);const extra=option.series.find(series=>series.name.startsWith('Additional clusters'));assert.match(option.tooltip.formatter({data:extra.data[0]}),/Cluster 21/);assert.match(option.tooltip.formatter({data:extra.data[0]}),/not calibrated confidence/);assert.doesNotMatch(option.tooltip.formatter({data:extra.data[0]}),/Y:/);const chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:400,height:184});try{chart.setOption(option);assert.ok(chart.getModel().getComponent('grid').coordinateSystem.getRect().height>=100);const marker=chart.getModel().getSeriesByIndex(0).getData().getItemGraphicEl(0),paths=[];marker.traverse(element=>{if(element.type==='path'&&element.getUpdatedPathProxy)paths.push(element.getUpdatedPathProxy().data.length);});assert.ok(paths.some(length=>length>=36),'Noise must render an explicit plus path, rather than an unsupported-symbol rectangle fallback');assert.doesNotMatch(chart.renderToSVGString(),/NaN|Infinity/);}finally{chart.dispose();}});
test('missingness keeps full-source omitted counts and distinct NULL/observed pattern symbols without source selectors',()=>{const patterns=[{mask:0,states:[false,false],missing_columns:[],observed_columns:['a','b'],count:4,fraction:.4},{mask:3,states:[true,true],missing_columns:['a','b'],observed_columns:[],count:3,fraction:.3}],metadata={view:'patterns',policy:'NULL-only',selected_columns:['a','b'],source_rows:10,patterns:[...patterns,{mask:1,count:3}],omitted_pattern_count:1,omitted_row_count:3},option=chartOption({kind:'missingness'},{missingness:metadata,data:patterns,selections:[]},true);assert.equal(option.brush,undefined);assert.equal(option.series[0].data.reduce((n,row)=>n+row.value,0),7);assert.equal(option.series[2].symbol,'emptyCircle');assert.equal(option.series[3].symbol,'circle');assert.match(option.xAxis[1].name,/Omitted rows 3/);assert.match(option.tooltip.formatter({data:option.series[0].data[1]}),/3\/10/);const chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:400,height:300});try{chart.setOption(option);assert.doesNotMatch(chart.renderToSVGString(),/NaN|Infinity/);}finally{chart.dispose();}});
test('co-missing heatmap distinguishes pairwise NULL and finite-complete counts without faking an empty denominator percentage',()=>{const row={row:'a',column:'b',row_index:0,column_index:1,co_missing_count:2,pairwise_observed_count:3,pairwise_complete_count:1,denominator:5,fraction:.4},option=chartOption({kind:'missingness'},{missingness:{view:'co_missing',selected_columns:['a','b'],source_rows:5},data:[row]},true);const text=option.tooltip.formatter({data:option.series[0].data[0]});assert.match(text,/2 \/ 5/);assert.match(text,/Pairwise observed rows: 3/);assert.match(text,/Pairwise complete rows: 1/);assert.equal(option.brush,undefined);});
test('PACF unavailable lags stay null, constant results have a visible unavailable cue and no spurious reference lines',()=>{const cohort={cadence:'monthly',scope_applied:'latest'},rows=[{lag:0,x:0,value:1,status:'reference_identity'},{lag:1,x:1,value:.4,status:'finite'},{lag:2,x:2,value:null,status:'unavailable_numerical'}],meta={selected_rows:20,effective_lags:2,cohort,reference_band:{lower:-.4,upper:.4}},option=chartOption({kind:'pacf'},{pacf:meta,data:rows},true);assert.equal(option.series[0].data[2].value[1],null);assert.match(option.yAxis.name,/Partial autocorrelation/);assert.match(option.tooltip.formatter({data:option.series[0].data[2]}),/Numerically unavailable/);assert.equal(option.brush,undefined);const empty=chartOption({kind:'pacf'},{pacf:meta,data:rows.map(row=>({...row,value:null}))});assert.equal(empty.series[0].markLine,undefined);assert.match(empty.graphic.style.text,/unavailable/);});
test('classifier reliability separates equality reference and preserves empty-bin gaps; PR step matches AP convention',()=>{const option=chartOption({kind:'line'},{diagnostic_key:'reliability',diagnostic_receipt:{evaluation_rows:12,positive_class:'yes'},x_label:'Mean predicted positive probability',y_label:'Observed positive fraction',data:[{x:.1,value:.2,count:10,group:'Observed positive fraction'},{x:.5,value:null,count:0,group:'Observed positive fraction'},{x:0,value:0,group:'Reference equality'},{x:1,value:1,group:'Reference equality'}]},false,true);assert.equal(option.series.length,2);assert.equal(option.series[0].data[1].value[1],null);assert.equal(option.series[0].connectNulls,false);assert.equal(option.series[1].silent,true);const pr=chartOption({kind:'line'},{diagnostic_key:'precision_recall',diagnostic_receipt:{prevalence:.1,evaluation_rows:12,positive_class:'yes'},data:[{x:1,value:.1,group:'Precision'},{x:0,value:1,group:'Precision'}]},false,true);assert.equal(pr.series[0].step,'end');assert.equal(pr.series[1].data[0].value[1],.1);const chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:400,height:200});try{chart.setOption(option);assert.ok(chart.getModel().getComponent('grid').coordinateSystem.getRect().height>=100);assert.doesNotMatch(chart.renderToSVGString(),/NaN|Infinity/);}finally{chart.dispose();}});
test('derived residual QQ labels the residual and evaluation reference without claiming native measurement ties',()=>{const option=chartOption({kind:'qq',y:'wrong-predictor'},{diagnostic_key:'residual_qq',qq:{derived_residual:true,valid_rows:2,thinned:false,y_coordinate_scale:1,groups:[{group_key:'r',label:'Residuals',valid_rows:2}],reference_segments:[]},data:[{x:-.67,y:-1,group_key:'r',observed_text:'-1',rank:1,group_n:2},{x:.67,y:1,group_key:'r',observed_text:'1',rank:2,group_n:2}],selections:[]});assert.match(option.yAxis.name,/Residual/);assert.doesNotMatch(option.yAxis.name,/wrong-predictor/);const text=option.tooltip.formatter({data:option.series[0].data[0]});assert.doesNotMatch(text,/Matching native ties|undefined/);assert.match(text,/Full-evaluation/);});

test('PACF projected-constant status retains a visible precision qualification when native distinctions merge',()=>{const option=chartOption({kind:'pacf'},{pacf:{selected_rows:4,effective_lags:2,projection_warning:'Native HUGEINT distinctions may merge in Float64.',cohort:{cadence:'1',scope_applied:'full'},reference_band:{lower:-.5,upper:.5}},data:[0,1,2].map(lag=>({x:lag,lag,value:null,status:'unavailable_constant'}))});assert.match(option.yAxis.name,/Float64 precision warning/);assert.match(option.graphic.style.text,/unavailable/);assert.equal(option.series[0].markLine,undefined);});

test('compact residual QQ keeps the complete scale exponent on a concise separate semantic line',()=>{const factor=.31423373907815444;const option=chartOption({kind:'qq',y:'source'},{diagnostic_key:'residual_qq',qq:{derived_residual:true,valid_rows:1,thinned:false,y_coordinate_scale:factor,groups:[{group_key:'r',label:'Residuals',valid_rows:1}],reference_segments:[]},data:[{x:0,y:1,group_key:'r',observed_text:String(factor),rank:1,group_n:1}],selections:[]},false,true);assert.match(option.yAxis.name,/× 3\.14234e-1\)\nFull finite quantiles/);assert.doesNotMatch(option.yAxis.name,/314233739/);assert.match(option.tooltip.formatter({data:option.series[0].data[0]}),/0\.31423373907815444/);assert.match(option.aria.label.description,/0\.31423373907815444/);assert.equal(option.grid.top,40);});

test('compact default confusion heatmap retains counts and class identity with usable bounded margins',()=>{const data=[[0,0,32],[1,0,0],[0,1,0],[1,1,48]],payload={kind:'heatmap',x_labels:['negative','positive'],y_labels:['negative','positive'],x_name:'Predicted class',y_name:'Actual class',value_min:0,value_max:48,value_format:'count',data};const option=chartOption({kind:'heatmap'},payload,false,true);assert.equal(option.grid.bottom,55);assert.equal(option.grid.left,68);assert.equal(option.grid.right,46);assert.equal(option.visualMap.orient,'vertical');assert.equal(option.visualMap.bottom,undefined);assert.equal(option.xAxis.name,'Predicted class');assert.equal(option.yAxis.name,'Actual class');assert.deepEqual(option.series[0].data,data);assert.deepEqual(option.xAxis.data,payload.x_labels);assert.equal(option.visualMap.max,48);assert.match(option.tooltip.formatter({value:[1,1,48]}),/Actual class: positive.*\nPredicted class: positive.*\n48/);});
