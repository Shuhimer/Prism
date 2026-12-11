import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import ts from '@typescript/typescript6';
import * as echarts from 'echarts';
const forestOptionsURL='data:text/javascript;base64,'+Buffer.from(ts.transpileModule(await readFile(new URL('../../src/features/charts/forestOptions.ts',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText).toString('base64');
const networkURL='data:text/javascript;base64,'+Buffer.from(ts.transpileModule(await readFile(new URL('../../src/features/charts/networkOptions.ts',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText).toString('base64');
const missingnessOptionsURL='data:text/javascript;base64,'+Buffer.from(ts.transpileModule(await readFile(new URL('../../src/features/charts/missingnessOptions.ts',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText).toString('base64');
const diagnosticOptionsURL='data:text/javascript;base64,'+Buffer.from(ts.transpileModule(await readFile(new URL('../../src/features/charts/diagnosticOptions.ts',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText).toString('base64');
const frameURL='data:text/javascript;base64,'+Buffer.from(ts.transpileModule(await readFile(new URL('../../src/lib/async/frameTask.ts',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.ESNext}}).outputText).toString('base64');
const source = await readFile(new URL('../../src/features/charts/chartOptions.ts', import.meta.url), 'utf8');
let extended=ts.transpileModule(await readFile(new URL('../../src/features/charts/extendedOptions.ts',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const scaleURL='data:text/javascript;base64,'+Buffer.from(ts.transpileModule(await readFile(new URL('../../src/features/charts/coordinateScale.ts',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText).toString('base64');
extended=extended.replace("'./coordinateScale'",JSON.stringify(scaleURL));
const js = ts.transpileModule(source.replace("'./forestOptions'",JSON.stringify(forestOptionsURL)).replace("'./missingnessOptions'",JSON.stringify(missingnessOptionsURL)).replace("'./diagnosticOptions'",JSON.stringify(diagnosticOptionsURL)).replace("'./networkOptions'",JSON.stringify(networkURL)).replace("'./coordinateScale'",JSON.stringify(scaleURL)).replace("'./extendedOptions'", `'data:text/javascript;base64,${Buffer.from(extended).toString('base64')}'`), { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText;
const { chartOption,solidTextColor,candleTime } = await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
const selectionJS=ts.transpileModule(await readFile(new URL('../../src/features/analytics/diagnosticSelection.ts',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {selectDiagnostic}=await import(`data:text/javascript;base64,${Buffer.from(selectionJS).toString('base64')}`);
const correlationSource=ts.transpileModule(await readFile(new URL('../../src/features/analytics/correlationPresentation.ts',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {correlationPlot,correlationCellText}=await import(`data:text/javascript;base64,${Buffer.from(correlationSource).toString('base64')}`);
test('saved regression axes and tooltip dimensions describe observed target and prediction',()=>{
  for(const method of ['regression','ridge','lasso','elasticnet','huber','quantile_regression','random_forest_regression','gradient_boosting_regression','svr','pls_regression']){
    const saved={method,parameters:{target:'monthly_spend_usd',features:['age_years','annual_income_usd']},plot:{kind:'scatter',data:[{x:100,y:110,group:'Prediction',size:1}]}};
    const before=JSON.stringify(saved),selected=selectDiagnostic(saved).result;
    assert.equal(JSON.stringify(saved),before);
    const option=chartOption({kind:'scatter',x:'age_years',y:'annual_income_usd'},selected.plot);
    assert.equal(option.xAxis.name,'Actual: monthly_spend_usd');
    assert.equal(option.yAxis.name,'Prediction: monthly_spend_usd');
    assert.equal(option.brush,undefined);
    assert.deepEqual(option.series[0].data[0].value.slice(0,2),[100,110]);
    const chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:900,height:500});
    try{
      chart.setOption(option);
      const tooltip=chart.getModel().getSeriesByIndex(0).formatTooltip(0,false);
      assert.equal(tooltip.blocks.find(block=>block.name==='Actual: monthly_spend_usd').value,100);
      assert.equal(tooltip.blocks.find(block=>block.name==='Prediction: monthly_spend_usd').value,110);
      assert.match(chart.renderToSVGString(),/Actual: monthly_spend_usd/);
      assert.match(chart.renderToSVGString(),/Prediction: monthly_spend_usd/);
    }finally{chart.dispose();}
  }
});
test('regression fallback preserves explicit diagnostic labels and raw feature coordinates',()=>{
  const plot={kind:'scatter',x_label:'Fitted value',y_label:'Residual: actual − prediction',data:[{x:4,y:-1,group:'Residual',size:1}]};
  const result={method:'regression',parameters:{target:'spend'},plot,diagnostics:{residual_vs_fitted:{status:'available',plot}}};
  for(const key of [undefined,'residual_vs_fitted']){
    const selected=selectDiagnostic(result,key).result;
    const option=chartOption({kind:'scatter',x:'age',y:'income'},selected.plot);
    assert.equal(option.xAxis.name,'Fitted value');
    assert.equal(option.yAxis.name,'Residual: actual − prediction');
  }
  for(const method of ['kmeans','dbscan','pca','regression_compare']){
    const raw={method,plot:{kind:'scatter',data:[{x:2,y:3,group:'A',size:1}]}};
    assert.equal(selectDiagnostic(raw).result,raw);
    const option=chartOption({kind:'scatter',x:'age',y:'income'},raw.plot);
    assert.equal(option.xAxis.name,'age');
    assert.equal(option.yAxis.name,'income');
    assert.deepEqual(option.series[0].data[0].value.slice(0,2),[2,3]);
  }
});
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
test('extended point tooltips recover native timestamps and selections after grouping', () => {
  const rows = [
    { x: start, y: start, size: 4, group: '<A>' },
    { x: start + 1000, y: start + 2000, size: 9, group: 'B' },
    { x: start + 2000, y: start + 4000, size: 16, group: '<A>' },
  ];
  const selections = rows.map(row => ({
    conditions: [{ column: 'created', operator: 'range', lower: row.x, upper: row.x }],
  }));
  const option = chartOption({ kind: 'bubble', x: 'Created', y: 'Updated' }, {
    kind: 'bubble', extended: true, point_mode: 'full', x_axis_type: 'time', y_axis_type: 'time',
    time_zone: 'Asia/Seoul', y_time_zone: 'America/New_York', time_unit: 'raw', data: rows, selections,
  }, true);
  assert.deepEqual(option.series.map(series => series.name), ['<A>', 'B']);
  const chart = echarts.init(null, null, { renderer: 'svg', ssr: true, width: 600, height: 400 });
  try {
    chart.setOption(option);
    const point = chart.getModel().getSeriesByIndex(0).getData().getRawDataItem(1);
    assert.deepEqual(point.value, [rows[2].x, rows[2].y, rows[2].size]);
    assert.deepEqual(point.linkedSelection, selections[2]);
    const tooltip = option.tooltip.formatter({ data: point });
    assert.match(tooltip, /Created: .*09:00:02\.000/);
    assert.match(tooltip, /Updated: .*19:00:04\.000/);
    assert.match(tooltip, /Series group: &lt;A&gt;/);
  } finally {
    chart.dispose();
  }
});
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
  assert.deepEqual(option.series.map(series => series.data.map(point => point.value)), [[7, null], [0, 2]]);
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

test('reported forest keeps duplicate lanes, a point outside bounds, native tuple selection and original-unit tooltip',()=>{
 const rows=[{lane:0,label:'same',estimate:1,lower:2,upper:3,estimate_text:'10000000000000001',lower_text:'10000000000000002',upper_text:'10000000000000003',matching_tuple_rows:2},{lane:1,label:'same',estimate:4,lower:3,upper:5,estimate_text:'10000000000000004',lower_text:'10000000000000003',upper_text:'10000000000000005'}];const selections=rows.map(()=>({conditions:[{column:'label',operator:'in',values:['same']}]}));
 const payload={kind:'forest',forest:{valid_rows:2,source_rows:3,excluded_rows:1,coordinate_scale:1,coordinate_origin_text:'10000000000000000',reference_value:1,reference_coordinate:-9999999999999999},data:rows,selections};const option=chartOption({kind:'forest',color:'#6c5ce7'},payload,false,true);assert.deepEqual(option.yAxis.data,['same','same']);assert.deepEqual(option.series[0].data[0].linkedSelection,selections[0]);assert.deepEqual(option.series[0].data[0].value,[0,2,3,1]);assert.match(option.xAxis.name,/Offset and scaled/);assert.match(option.tooltip.formatter({data:option.series[0].data[0]}),/10000000000000001/);assert.match(option.aria.label.description,/raw=10000000000000000/);const chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:500,height:300});try{chart.setOption(option);assert.match(chart.renderToSVGString(),/<path/);}finally{chart.dispose();}
 const many=chartOption({kind:'forest'}, {...payload,data:Array.from({length:500},(_,lane)=>({...rows[0],lane}))});assert.equal(many.series[0].data.length,500);assert.equal(many.dataZoom[0].endValue,19);assert.equal(many.dataZoom[0].filterMode,'weakFilter');const compact=chartOption({kind:'forest'},{...payload,data:Array.from({length:500},(_,lane)=>({...rows[0],lane}))},false,true);assert.equal(compact.dataZoom[0].endValue,7);assert.equal(compact.series[0].data.length,500);
});
test('one-dimensional legacy model projections hide a display-only Y and never name a second feature',()=>{const option=chartOption({kind:'scatter',x:'wrong',y:'fake-second'},{kind:'scatter',x_label:'PC1',y_label:'Display strip',projection:{kind:'one_dimensional_strip',coordinate_count:1,axes:['PC1'],y_display_only:true},data:[{x:2,y:0,group:'PCA',size:1}]},false,true);assert.equal(option.yAxis.show,false);assert.match(option.tooltip.formatter({data:option.series[0].data[0]}),/PC1: 2/);assert.doesNotMatch(option.tooltip.formatter({data:option.series[0].data[0]}),/fake-second|Y:/);});
test('Kaplan–Meier uses step-after baseline and explicit non-color censor marks with real risk counts',()=>{const payload={kind:'line',x_label:'Duration',data:[{x:0,value:1,time_text:'0',at_risk:4,events:0,censored:0},{x:1,value:.75,time_text:'1',at_risk:4,events:1,censored:1}],censor_marks:[{x:1,y:.75,time_text:'1',at_risk:4,events:1,count:1}]};const option=chartOption({kind:'line'},payload,false,true);assert.equal(option.series[0].step,'end');assert.deepEqual(option.series[0].data[0].value,[0,1]);assert.match(option.series[1].symbol,/path:/);assert.equal(option.yAxis.max,1);assert.match(option.tooltip.formatter({data:option.series[1].data[0]}),/At risk: 4.*\nEvents: 1.*\nCensored: 1/);});
test('distribution evidence qualifies affine units, preserves raw outlier text and full contributing counts',()=>{const row={x:0,label:'A',group_key:'a',values:[0,1,2,3,4],values_text:['1e20','1e20+1','1e20+2','1e20+3','1e20+4'],outliers:[-1,5],outlier_texts:['0','2e20'],outlier_count:200,displayed_outlier_count:2,count:1000};const payload={kind:'box',extended:true,y_label:'Value',data:[row],distribution_summary:{kind:'box',algorithm:'Full-source quartiles',quantile_method:'type7',approximate:false,valid_rows:1000,excluded_rows:2,measurement_origin_text:'100000000000000000000',measurement_coordinate_scale:1,density_coordinate_scale:1,groups:[{group_key:'a',valid_rows:1000}]}};const option=chartOption({kind:'box'},payload);assert.match(option.yAxis.name,/Offset and scaled/);assert.match(option.tooltip.formatter({data:option.series[1].data[1]}),/2e20/);assert.match(option.tooltip.formatter({data:option.series[0].data[0]}),/2\/200/);});
test('legacy aggregate receipts supply per-group counts without changing old rows; overflow parts never become zero-sized composition',()=>{const data=[{label:'a',value:2}],payload={kind:'bar',data,aggregation:{groups:[{contributing_count:3,source_count:5,excluded_count:2,value_text:'2'}]}};const option=chartOption({kind:'bar',y:'mean'},payload);assert.match(option.tooltip.formatter({data:option.series[0].data[0]}),/Contributing rows: 3.*\nSource rows: 5.*\nExcluded rows: 2/);assert.deepEqual(data,[{label:'a',value:2}]);const failed=chartOption({kind:'pie'},{kind:'pie',data:[{label:'huge',value:null,value_status:'overflow',value_text:'3.4e308'},{label:'small',value:1}],aggregation:{}});assert.equal(failed.series,undefined);assert.match(failed.graphic[0].style.text,/Exceeds numeric range/);});
test('finite pie weights with an overflowing JS total use one common geometry factor and keep original values in tooltip',()=>{for(const extended of [false,true]){const payload={kind:'pie',extended,data:[{label:'A',x:'A',value:1.7e308},{label:'B',x:'B',value:1.7e308}],aggregation:{groups:[{value_text:'1.7e308'},{value_text:'1.7e308'}]}};const option=chartOption({kind:'pie'},payload);assert.equal(option.series[0].data[0].value,1);assert.equal(option.series[0].data[1].value,1);assert.match(option.tooltip.formatter({data:option.series[0].data[0]}),/1.7e\+?308/);assert.equal(payload.data[0].value,1.7e308);}});

test('waterfall never replaces an overflowed contribution with zero or plots an unsafe cumulative prefix',()=>{for(const data of [[{label:'A',value:null,value_status:'overflow',value_text:'3.4e308'}],[{label:'A',value:1.7e308},{label:'B',value:1.7e308},{label:'C',value:-1.7e308}],[{label:'A',value:-1.7e308},{label:'B',value:1.7e308},{label:'C',value:1.7e308}]]){for(const extended of [false,true]){const original=JSON.stringify(data),option=chartOption({kind:'waterfall'}, {kind:'waterfall',extended,data,aggregation:{}});assert.equal(option.series,undefined);assert.match(option.graphic[0].style.text,/Exceeds numeric range/);assert.equal(JSON.stringify(data),original);}}const ordinary=chartOption({kind:'waterfall'},{kind:'waterfall',data:[{label:'A',value:-5},{label:'B',value:8},{label:'C',value:-1}],aggregation:{}});assert.equal(ordinary.graphic,undefined);assert.deepEqual(ordinary.series[0].data,[-5,-5,2]);assert.deepEqual(ordinary.series[1].data.map(item=>item.value),[5,8,1]);});
test('legacy raw scatter and one-dimensional strips use finite display extents and retain original-unit tooltips',()=>{for(const strip of [false,true])for(const values of [[-1.6e308,1.6e308],[1e-320,2e-320],[Number.MAX_VALUE,Number.MAX_VALUE]]){const payload={kind:'scatter',x_label:'Raw X',y_label:'Raw Y',...(strip?{projection:{kind:'one_dimensional_strip',coordinate_count:1,axes:['Raw X'],y_display_only:true}}:{}),data:values.map((x,i)=>({x,y:strip?0:values[1-i],group:String(i),size:1}))};const option=chartOption({kind:'scatter'},payload,false,true),chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:400,height:190});try{chart.setOption(option);const point=option.series[0].data[0].value,pixel=chart.convertToPixel({seriesIndex:0},point);assert.ok(pixel.every(Number.isFinite));assert.ok(chart.getModel().getComponent('xAxis').axis.scale.getExtent().every(Number.isFinite));assert.match(option.tooltip.formatter({data:option.series[0].data[0]}),new RegExp(String(values[0]).replace(/[+.*?^${}()|[\]\\]/g,'\\$&')));if(strip)assert.equal(option.yAxis.show,false);assert.deepEqual(payload.data.map(r=>r.x),values);}finally{chart.dispose();}}const native=chartOption({kind:'scatter'},{kind:'scatter',data:[{x:1e200,y:2e200,group:'A',size:1}],selections:[{conditions:[{column:'x',operator:'range',lower:1e200,upper:1e200}]}]});assert.equal(native.series[0].data[0].value[0],1);assert.equal(native.series[0].data[0].linkedSelection.conditions[0].lower,1e200);});
test('native extreme scatter/bubble retain click predicates and GPU/Canvas project the same finite normalized hit coordinates',async()=>{const gpuCode=ts.transpileModule((await readFile(new URL('../../src/features/charts/GpuScatter.ts',import.meta.url),'utf8')).replace("'../../lib/async/frameTask'",JSON.stringify(frameURL)),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText,{scatterAccess,gpuScatterEligible}=await import('data:text/javascript;base64,'+Buffer.from(gpuCode).toString('base64'));for(const kind of ['scatter','bubble'])for(const extended of [false,true]){const xs=[-1.6e308,-.8e308,0,.8e308,1.6e308],ys=[1e-320,1.5e-320,2e-320,2.5e-320,3e-320],selections=xs.map((x,i)=>({conditions:[{column:'rawx',operator:'range',lower:x,upper:x},{column:'rawy',operator:'range',lower:ys[i],upper:ys[i]}]})),payload={kind,extended,x_axis_type:'value',y_axis_type:'value',data:xs.map((x,i)=>({x,y:ys[i],size:4,group:'A'})),selections};const option=chartOption({kind,x:'rawx',y:'rawy'},payload,false,true);assert.equal(gpuScatterEligible(option,false,1),true);assert.equal(gpuScatterEligible(option,true,1),false);assert.deepEqual(option.series[0].data[2].linkedSelection,selections[2]);assert.match(option.xAxis.name,/e\+308/);assert.match(option.yAxis.name,/e-32[01]/);const chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:400,height:300});try{chart.setOption(option);const point=option.series[0].data[2].value,pixel=chart.convertToPixel({seriesIndex:0},point),access=scatterAccess(chart,0),fast=access.project?.(...point);assert.ok(pixel.every(Number.isFinite));assert.ok(fast);assert.ok(Math.abs(fast[0]-pixel[0])<1e-6);assert.ok(Math.abs(fast[1]-pixel[1])<1e-6);assert.equal(access.color(2),chart.getVisual({seriesIndex:0,dataIndex:2},'color'));assert.match(option.tooltip.formatter({data:option.series[0].data[1]}),/8e\+307/);}finally{chart.dispose();}}});

test('saved and public analysis QQ uses its stored measurement label without a builder configuration',()=>{
 const qq={valid_rows:2,excluded_rows:0,y_coordinate_scale:1e20,thinned:false,groups:[{group_key:'all',label:'All',valid_rows:2}],reference_segments:[]},payload={kind:'qq',y_label:'Recorded measurement',qq,data:[{x:-.67,y:1,group_key:'all',observed_text:'1e20',rank:1,group_n:2,tie_count:1}]};
 const option=chartOption({kind:'qq'},payload,false,true);
 assert.match(option.yAxis.name,/Recorded measurement.*1.00000e\+20/);assert.doesNotMatch(option.yAxis.name,/undefined/);
 assert.match(option.tooltip.formatter({data:option.series[0].data[0]}),/Recorded measurement: 1e20/);
 const fallback=chartOption({kind:'qq'},{...payload,y_label:undefined},false,true,{size:'Size',outliers:'Outliers',observedQuantile:'Observed measurement'});assert.match(fallback.yAxis.name,/Observed measurement/);
});

test('compact KDE keeps original-unit axis names separate from its legend with a useful physical plot height',()=>{
 const payload={kind:'kde',extended:true,x_axis_type:'value',x_label:'measure',data:[{x:0,value:1,group:'All',group_key:'a'},{x:1,value:2,group:'All',group_key:'a'}],distribution_summary:{kind:'kde',measurement_origin_text:'0',measurement_coordinate_scale:1e-20,density_coordinate_scale:1e19,valid_rows:2,excluded_rows:0,algorithm:'Binned Gaussian approximation',groups:[{group_key:'a',label:'All',valid_rows:2}]}};
 for(const name of ['measure','Detailed measurement column'])for(const height of [190,200]){const option=chartOption({kind:'kde',y:'measure'},{...payload,x_label:name},false,true),chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:400,height});
 try{chart.setOption(option);const rect=chart.getModel().getComponent('grid').coordinateSystem.getRect();assert.ok(rect.height>=100);
 const textBounds=text=>chart.getZr().storage.getDisplayList(true).filter(el=>el.style?.text===text).map(el=>{const bounds=el.getBoundingRect().clone();bounds.applyTransform(el.getComputedTransform());return bounds;});
 const xName=textBounds(option.xAxis.name)[0],legendGroup=chart.getViewOfComponentModel(chart.getModel().getComponent('legend')).group,legend=legendGroup.getBoundingRect().clone();legend.applyTransform(legendGroup.getComputedTransform());assert.ok(xName&&legend);assert.ok(xName.y+xName.height+4<=legend.y);assert.ok(xName.y>=0&&xName.y+xName.height<=height);assert.ok(xName.x>=0&&xName.x+xName.width<=400);
 const xView=chart.getViewOfComponentModel(chart.getModel().getComponent('xAxis')).group;xView.traverse(el=>{if(el.type==='text'&&el.style?.text!==option.xAxis.name&&!el.ignore&&!el.invisible){const bounds=el.getBoundingRect().clone();bounds.applyTransform(el.getComputedTransform());assert.ok(bounds.y+bounds.height<xName.y);}});
 for(const line of option.yAxis.name.split('\n')){const bounds=textBounds(line.trim())[0];assert.ok(bounds);assert.ok(bounds.y>=0&&bounds.y+bounds.height<=height);}
 }finally{chart.dispose();}}
});

test('density2d constant axes render finite one-pixel occupied strips without source padding or fake variation',()=>{
 for(const value of [1e16,-1e16,1e308,Number.MAX_VALUE,-Number.MAX_VALUE,0,1e-320])for(const both of [false,true]){
 const row={x:value,x_end:value,y:both?value:0,y_end:both?value:1,value:10},selection={conditions:[{column:'constant_x',operator:'range',lower:value,upper:value,upper_inclusive:true}]},payload={kind:'density2d',extended:true,x_axis_type:'value',y_axis_type:'value',x_label:'constant_x',y_label:'measure_y',density2d:{constant_axes:both?{x:value,y:value}:{x:value},valid_rows:10,excluded_rows:0,constant_axis_policy:'One occupied bin at the observed coordinate; display strip only.'},data:[row],selections:[selection]},option=chartOption({kind:'density2d',x:'constant_x',y:'measure_y'},payload,true,true),chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:400,height:190});
 try{chart.setOption(option);const group=chart.getModel().getSeriesByIndex(0).getData().getItemGraphicEl(0),element=group.childOfName('occupied-bin'),hit=group.childOfName('constant-axis-hit-target');assert.ok(element&&hit);assert.ok(Object.values(element.shape).filter(v=>typeof v==='number').every(Number.isFinite));assert.equal(element.shape.width,1);assert.equal(hit.shape.width,6);assert.equal(hit.style.fill,'rgba(0,0,0,0)');assert.equal(hit.shape.x+hit.shape.width/2,element.shape.x);if(both){assert.equal(element.shape.height,1);assert.equal(hit.shape.height,6);assert.equal(hit.shape.y+hit.shape.height/2,element.shape.y);}else{assert.equal(hit.shape.height,element.shape.height);assert.equal(hit.shape.y,element.shape.y);}assert.ok(chart.getModel().getComponent('grid').coordinateSystem.getRect().height>=100);assert.equal(option.visualMap.orient,'vertical');assert.equal(option.xAxis.axisLabel.formatter(1.8976931348623158),'1.89769');if(both)assert.equal(option.yAxis.axisLabel.formatter(1.8976931348623158),'1.89769');else assert.equal(option.yAxis.axisLabel.formatter,undefined);assert.match(option.xAxis.name,/Constant value/);assert.match(option.tooltip.formatter({data:option.series[0].data[0]}),new RegExp(String(value).replace(/[+.*?^${}()|[\]\\]/g,'\\$&')));const rawText=option.tooltip.formatter({data:option.series[0].data[0]});assert.equal(rawText.split('<br/>')[0],`constant_x: ${value}`);if(both)assert.equal(rawText.split('<br/>')[1],`measure_y: ${value}`);assert.equal(option.series[0].data[0].linkedSelection,selection);assert.equal(option.series[0].data[0].sourceRow,row);assert.doesNotMatch(chart.renderToSVGString(),/NaN|Infinity/);assert.equal(payload.data[0].x_end,value);
 }finally{chart.dispose();}
 }
 const epoch=1735689600000,payload={kind:'density2d',extended:true,x_axis_type:'time',y_axis_type:'value',time_zone:'UTC',data:[{x:epoch,x_end:epoch,y:1e308,y_end:1e308,value:10}],density2d:{constant_axes:{x:epoch,y:1e308},valid_rows:10,excluded_rows:0}},option=chartOption({kind:'density2d',x:'date',y:'measure'},payload,false,true);assert.equal(option.xAxis.type,'time');assert.equal(typeof option.xAxis.axisLabel.formatter(epoch),'string');assert.match(option.xAxis.axisLabel.formatter(epoch),/2025/);assert.equal(option.series[0].data[0].value[0],epoch);assert.match(option.tooltip.formatter({data:option.series[0].data[0]}),/2025/);
});

test('density tooltip escapes every HTML line and stays noninteractive even when a small viewport cannot fit away from the point',()=>{
 const row={x:1,x_end:1,y:2,y_end:2,value:10},payload={kind:'density2d',extended:true,x_axis_type:'value',x_label:'<img src=x onerror="bad">',y_label:'Y & \"',density2d:{constant_axes:{x:1,y:2},valid_rows:10,excluded_rows:0},data:[row]},option=chartOption({kind:'density2d'},payload,true,true,{size:'Size',outliers:'Outliers',translate:key=>key==='Count'?'<count&>':key});
 assert.equal(option.tooltip.renderMode,'html');assert.equal(option.tooltip.enterable,false);assert.match(option.tooltip.extraCssText,/pointer-events:none/);assert.match(option.tooltip.extraCssText,/max-width/);
 const text=option.tooltip.formatter({data:{sourceRow:{...row,x:'<raw &>',y:'"quoted"',value:'<script>'}}});assert.match(text,/&lt;img src=x onerror=&quot;bad&quot;&gt;/);assert.match(text,/&lt;raw &amp;&gt;/);assert.match(text,/&quot;quoted&quot;/);assert.match(text,/&lt;count&amp;&gt;: &lt;script&gt;/);assert.equal(text.split('<br/>').length,3);assert.doesNotMatch(text,/<img|<script|<count/);
 const position=option.tooltip.position([240,119],{},null,null,{contentSize:[250,80],viewSize:[398,270]});assert.ok(!(position[0]<=240&&position[0]+250>=240&&position[1]<=119&&position[1]+80>=119));
 const tiny=option.tooltip.position([40,30],{},null,null,{contentSize:[90,70],viewSize:[80,60]});assert.ok(tiny.every(Number.isFinite));assert.ok(tiny.every(v=>v>=0));assert.match(option.tooltip.extraCssText,/pointer-events:none/);
});

test('nonconstant density axes retain their existing tick policy at a tight large offset',()=>{
 const option=chartOption({kind:'density2d',x:'x',y:'y'},{kind:'density2d',extended:true,x_axis_type:'value',y_axis_type:'value',density2d:{constant_axes:{},valid_rows:2,excluded_rows:0},data:[{x:1e16,x_end:1e16+2,y:0,y_end:1,value:2}]},false,true);
 assert.equal(option.xAxis.axisLabel.formatter,undefined);assert.equal(option.yAxis.axisLabel.formatter,undefined);assert.equal(option.series[0].data[0].value[0],0);assert.equal(option.series[0].data[0].value[1],2);assert.equal(option.series[0].data[0].sourceRow.x,1e16);
});

test('tight density bins have translation-invariant geometry and native source rows',()=>{
 const rects=[];
 for(const origin of [0,1e16,-1e16]){
  const data=[{x:origin,x_end:origin+2,y:1,y_end:1,value:1},{x:origin+2,x_end:origin+4,y:1,y_end:1,value:2}];
  const option=chartOption({kind:'density2d',x:'Measure',y:'Y'},{kind:'density2d',extended:true,x_axis_type:'value',y_axis_type:'value',data,density2d:{constant_axes:{y:1},valid_rows:3,excluded_rows:0,bins_requested:20,bins_actual:{x:2,y:1}}},true);
  const chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:400,height:300});try{chart.setOption(option);const series=chart.getModel().getSeriesByIndex(0).getData();const shapes=data.map((_,i)=>series.getItemGraphicEl(i).childOfName('occupied-bin').shape);rects.push(shapes.map(r=>({x:r.x,width:r.width})));assert.deepEqual(option.series[0].data[0].sourceRow,data[0]);if(origin)assert.match(option.xAxis.name,/axis × 1/);assert.ok(!chart.renderToSVGString().includes('NaN'));}finally{chart.dispose();}
 }
 for(const shapes of rects.slice(1))assert.deepEqual(shapes,rects[0]);assert.ok(rects[0][0].width>100);
});

test('finite opposite-extreme interval bounds, envelope and points share finite geometry and original evidence',()=>{
 const rows=[0,1,2].map(x=>({x,label:String(x),lower:-1.6e308,upper:1.6e308,value:0})),selections=rows.map(row=>({conditions:[{column:'time',operator:'range',lower:row.x,upper:row.x}]}));
 const option=chartOption({kind:'interval',x:'time',y:'Estimate',lower:'Lower',upper:'Upper'},{kind:'interval',extended:true,x_axis_type:'value',data:rows,selections},true,true);
 assert.match(option.yAxis.name,/× 1e\+308/);const intervals=option.series.find(series=>series.name==='Supplied interval');assert.equal(intervals.data[0].value[0],0);assert.ok(Math.abs(intervals.data[0].value[1]+1.6)<1e-14);assert.ok(Math.abs(intervals.data[0].value[2]-1.6)<1e-14);assert.equal(intervals.data[0].sourceRow,rows[0]);assert.equal(intervals.data[0].linkedSelection,selections[0]);assert.match(option.tooltip.formatter({data:intervals.data[0]}),/-1.6e\+308/);
 const chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:400,height:250});try{chart.setOption(option);for(const series of chart.getModel().getSeries()){const data=series.getData(),points=data.getLayout('points');if(points)assert.ok([...points].every(Number.isFinite));const el=data.getItemGraphicEl(0);el?.traverse(node=>{if(node.shape?.points)assert.ok(node.shape.points.flat().every(Number.isFinite));if(node.shape&&'y1'in node.shape)assert.ok([node.shape.x1,node.shape.x2,node.shape.y1,node.shape.y2].every(Number.isFinite));});}assert.doesNotMatch(chart.renderToSVGString(),/NaN|Infinity/);}finally{chart.dispose();}
});

test('ordinary cartesian value engineering keeps actual finite layouts, raw readouts and native choices',()=>{
 for(const extended of [false,true])for(const kind of extended?['bar','line','area','horizontal','grouped','stacked','stacked_area','multi_line','combo','bullet','pareto']:['bar','line','area','horizontal','stacked']){
  const rows=[-1.6e308,0,1.6e308].map((value,x)=>({x,label:String(x),value,group:'A',secondary:value/1e8,target:value,cumulative:x*50})),selections=rows.map(row=>({conditions:[{column:'category',operator:'in',values:[row.label]}]})),payload={kind,extended,x_axis_type:extended?'value':'category',data:rows,selections};
  const option=chartOption({kind,x:'category',y:'Raw value',secondary_y:'Secondary',target:'Target'},payload,true,true),axis=kind==='horizontal'?option.xAxis:Array.isArray(option.yAxis)?option.yAxis[0]:option.yAxis;assert.match(axis.name,/× 1e\+308/);
  const chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:400,height:300});try{chart.setOption(option);let checked=0;for(const series of chart.getModel().getSeries()){const data=series.getData(),points=data.getLayout('points');if(points){assert.ok([...points].every(Number.isFinite),`${kind} point coordinates`);checked++;}for(let i=0;i<data.count();i++){const layout=data.getItemLayout(i);if(layout&&typeof layout==='object'&&'height'in layout){assert.ok([layout.x,layout.y,layout.width,layout.height].every(Number.isFinite),`${kind} bar geometry`);checked++;}}}assert.ok(checked>0,kind);assert.doesNotMatch(chart.renderToSVGString(),/NaN|Infinity/);const first=option.series[0].data[0];assert.equal(first.linkedSelection,selections[0]);assert.equal((first.sourceRow||first.valueEvidence).value,rows[0].value);assert.match(option.tooltip.formatter({data:first}),/-1.6e\+308/);}finally{chart.dispose();}
 }
});

test('combo axes normalize independently while percentages and preprojected components retain their own units',()=>{
 const option=chartOption({kind:'combo',x:'x',y:'Primary',secondary_y:'Secondary'},{kind:'combo',extended:true,data:[{x:0,value:1.6e308,secondary:1e-300}]},false,true);assert.match(option.yAxis[0].name,/1e\+308/);assert.match(option.yAxis[1].name,/1e-300/);assert.ok(Math.abs(option.series[0].data[0].value[1]-1.6)<1e-14);assert.equal(option.series[1].data[0].value[1],1);
 const percent=chartOption({kind:'percent_stacked',x:'x',y:'weight'},{kind:'percent_stacked',extended:true,data:[{x:0,value:100,raw_value:null,raw_value_status:'overflow',raw_value_text:'3.2e308'}]},false,true);assert.equal(percent.yAxis.max,100);assert.equal(percent.series[0].data[0].value[1],100);
 const scaled=chartOption({kind:'multi_line',x:'Order',y:'Value'},{kind:'multi_line',extended:true,coordinate_space:'engineering-scaled component values',display_scale:1e308,units:'measurement',data:[{x:0,value:1.6,raw_value:1.6e308,value_text:'1.6e308',group:'Trend'}]},false,true);assert.equal(scaled.series[0].data[0].value[1],1.6);
});

test('stack display accumulation remains finite when representable original parts have an unrepresentable raw sum',()=>{
 for(const extended of [false,true]){
  const option=chartOption({kind:'stacked',x:'Category',y:'Mass'},{kind:'stacked',extended,x_axis_type:'category',data:[{x:'A',label:'A',group:'first',value:1.6e308},{x:'A',label:'A',group:'second',value:1.6e308}]},false,true);
  const chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:400,height:250});try{chart.setOption(option);for(const series of chart.getModel().getSeries()){const layout=series.getData().getItemLayout(0);assert.ok([layout.x,layout.y,layout.width,layout.height].every(Number.isFinite));assert.ok(Math.abs(layout.height)>1);}assert.match(option.yAxis.name,/1e\+308/);}finally{chart.dispose();}
 }
});

test('already-safe waterfall prefixes scale only displayed bases/endpoints and retain the raw overflow guard',()=>{
 for(const extended of [false,true])for(const values of [[1.6e308],[1.6e308,-1.6e308]]){
  const rows=values.map((value,x)=>({x,label:String(x),value})),selections=rows.map(row=>({conditions:[{column:'category',operator:'in',values:[row.label]}]})),payload={kind:'waterfall',extended,data:rows,selections,aggregation:{}},before=structuredClone(payload),option=chartOption({kind:'waterfall',x:'category',y:'Change'},payload,false,true);
  assert.match(option.yAxis.name,/× 1e\+308/);assert.equal(option.series[1].data[0].linkedSelection,selections[0]);assert.equal((option.series[1].data[0].sourceRow||option.series[1].data[0].valueEvidence).value,values[0]);assert.match(option.tooltip.formatter({data:option.series[1].data[0]}),/1.6e\+308/);
  const chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:400,height:300});try{chart.setOption(option);const rect=chart.getModel().getComponent('grid').coordinateSystem.getRect();assert.ok(chart.getModel().getComponent('yAxis').axis.scale.getExtent().every(Number.isFinite));for(const series of chart.getModel().getSeries())for(let i=0;i<series.getData().count();i++){const r=series.getData().getItemLayout(i);assert.ok([r.x,r.y,r.width,r.height].every(Number.isFinite));assert.ok(r.x>=rect.x-.01&&r.x+r.width<=rect.x+rect.width+.01);assert.ok(Math.min(r.y,r.y+r.height)>=rect.y-.01&&Math.max(r.y,r.y+r.height)<=rect.y+rect.height+.01);}assert.deepEqual(payload,before);}finally{chart.dispose();}
 }
 for(const extended of [false,true]){const result=chartOption({kind:'waterfall'},{kind:'waterfall',extended,data:[{label:'A',value:1.6e308},{label:'B',value:1.6e308}],aggregation:{}});assert.equal(result.series,undefined);assert.match(result.graphic[0].style.text,/Exceeds numeric range/);}
});

test('legacy stacks preserve real unavailable rows while absent combinations retain their existing zero policy',()=>{
 for(const status of ['overflow','underflow']){
  const rows=[{x:'A',label:'A',group:'G',value:null,value_status:status,value_text:status==='overflow'?'3.2e308':'2e-324'},{x:'B',label:'B',group:'H',value:2,value_status:'finite'}],selections=rows.map(row=>({conditions:[{column:'Category',operator:'in',values:[row.label]}]})),before=structuredClone(rows);
  for(const extended of [false,true]){
   const option=chartOption({kind:'stacked',x:'Category',y:'Amount'},{kind:'stacked',extended,data:rows,selections,aggregation:{groups:rows}},false,true),g=option.series.find(s=>s.name==='G'),h=option.series.find(s=>s.name==='H');
   assert.equal(extended?g.data[0].value[1]:g.data[0].value,null);assert.equal((g.data[0].sourceRow||g.data[0].valueEvidence).value_status,status);assert.equal(g.data[0].linkedSelection,selections[0]);assert.equal(extended?h.data[1].value[1]:h.data[1].value,2);assert.equal(h.data[1].linkedSelection,selections[1]);
   if(!extended){assert.equal(g.data[1].value,0);assert.equal(g.data[1].linkedSelection,undefined);assert.deepEqual(g.data[1].valueEvidence,{});}
  }
  assert.deepEqual(rows,before);
 }
});

test('scaled waterfall tooltips keep full raw text but escape HTML and pass pointer events to native bars',()=>{
 for(const extended of [false,true]){
  const raw='1'+'6'.repeat(308),row={x:'<bin&>',label:'<img src=x onerror="bad">',group:'"<group>"',value:1.6e308,value_text:raw,value_status:'finite'},option=chartOption({kind:'waterfall',x:'Category',y:'<amount&>'},{kind:'waterfall',extended,data:[row],aggregation:{}},true,true),tooltip=option.tooltip;
  assert.equal(tooltip.renderMode,'html');assert.equal(tooltip.enterable,false);assert.match(tooltip.extraCssText,/pointer-events:none/);assert.match(tooltip.extraCssText,/max-width/);assert.match(tooltip.extraCssText,/overflow-wrap:anywhere/);
  const text=tooltip.formatter({data:option.series[1].data[0]});assert.match(text,new RegExp(raw));assert.doesNotMatch(text,/<img|<group>|<amount/);assert.match(text,/&lt;/);assert.match(text,/<br\/>/);
 }
});

test('ordinary continuous numeric dimension axes retain finite geometry, original choices and raw readouts in both orientations',()=>{
 for(const extended of [false,true])for(const kind of extended?['line','area','bar','horizontal','grouped','stacked','percent_stacked','stacked_area','multi_line','combo','pareto','bullet','interval','waterfall']:['line','area','bar','horizontal','stacked','waterfall']){
  const xs=[-1.6e308,0,1.6e308],rows=xs.map((x,i)=>({x,label:String(x),value:kind==='percent_stacked'?100:i+1,lower:i+.5,upper:i+1.5,secondary:i+2,target:i+2,cumulative:i*50,group:'A'})),selections=rows.map(row=>({conditions:[{column:'Order',operator:'range',lower:row.x,upper:row.x}]})),payload={kind,extended,x_axis_type:'value',data:rows,selections,aggregation:{}},before=structuredClone(payload),option=chartOption({kind,x:'Order',y:'Measure',secondary_y:'Secondary'},payload,true,true),dimension=kind==='horizontal'?option.yAxis:option.xAxis;
  assert.match(dimension.name,/× 1e\+308/);assert.equal(dimension.min,undefined,'Preserve auto/nice spacing and bar bandwidth');assert.equal(dimension.max,undefined);
  const series=kind==='interval'?option.series.find(s=>s.name==='Supplied interval'):kind==='waterfall'?option.series[1]:option.series[0],first=series.data[0];assert.equal(first.linkedSelection,selections[0]);assert.match(option.tooltip.formatter({data:first}),/-1.6e\+308/);
  const chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:400,height:300});try{chart.setOption(option);const rect=chart.getModel().getComponent('grid').coordinateSystem.getRect();let checked=0;for(const runtime of chart.getModel().getSeries()){const data=runtime.getData(),points=data.getLayout('points');if(points){assert.ok([...points].every(Number.isFinite),kind);checked++;}for(let i=0;i<data.count();i++){const r=data.getItemLayout(i);if(r&&'width'in r){assert.ok([r.x,r.y,r.width,r.height].every(Number.isFinite),kind);assert.ok(Math.min(r.x,r.x+r.width)>=rect.x-.01&&Math.max(r.x,r.x+r.width)<=rect.x+rect.width+.01,`${kind} in-grid X`);assert.ok(Math.min(r.y,r.y+r.height)>=rect.y-.01&&Math.max(r.y,r.y+r.height)<=rect.y+rect.height+.01,`${kind} in-grid Y`);checked++;}data.getItemGraphicEl(i)?.traverse(node=>{if(node.shape?.points){assert.ok(node.shape.points.flat().every(Number.isFinite),kind);checked++;}if(node.shape&&'x1'in node.shape){assert.ok([node.shape.x1,node.shape.x2,node.shape.y1,node.shape.y2].every(Number.isFinite),kind);checked++;}});}}assert.ok(checked>0,kind);assert.doesNotMatch(chart.renderToSVGString(),/NaN|Infinity/);assert.deepEqual(payload,before);}finally{chart.dispose();}
 }
});

test('numeric dimension scaling does not alter ordinary and temporal coordinates',()=>{
 for(const extended of [false,true])for(const type of ['value','time']){const xs=type==='time'?[start,start+86400000]:[1,2],option=chartOption({kind:'line',x:'Order',y:'Measure'},{kind:'line',extended,x_axis_type:type,data:xs.map(x=>({x,label:String(x),value:2}))},false,true);assert.equal(option.xAxis.type,type);assert.doesNotMatch(option.xAxis.name||'',/×/);assert.deepEqual(option.series[0].data.map(d=>d.value[0]),xs);}
});

test('matrix color positions are unit invariant without changing palette, source rows or unavailable cells',()=>{
 const colors=[];
 for(const scale of [1,1e308,1e-300]){
  const rows=[-1.6,0,1.6].map((v,i)=>({x:String(i),label:String(i),group:'G',value:v*scale})),before=structuredClone(rows),selections=rows.map(row=>({conditions:[{column:'Category',operator:'in',values:[row.x]},{column:'Group',operator:'in',values:['G']}]})),option=chartOption({kind:'matrix_heatmap',x:'Category',y:'Amount',group:'Group'},{kind:'matrix_heatmap',extended:true,data:rows,selections},true,true),chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:400,height:300});try{chart.setOption(option);colors.push(rows.map((_,dataIndex)=>chart.getVisual({seriesIndex:0,dataIndex},'color')));assert.equal(option.series[0].data[2].sourceRow,rows[2]);assert.equal(option.series[0].data[2].linkedSelection,selections[2]);assert.ok(option.tooltip.formatter({data:option.series[0].data[2]}).includes(String(rows[2].value)));if(scale!==1)assert.match(option.visualMap.formatter(1),/×.*e[+-]/);assert.deepEqual(rows,before);}finally{chart.dispose();}
 }
 assert.deepEqual(colors[1],colors[0]);assert.deepEqual(colors[2],colors[0]);assert.equal(new Set(colors[0]).size,3);
 for(const values of [[-.16,0,.16],[.1,.2,.4],[-.1,-.2,-.4],[.2,.2],[-.2,-.2],[0,0]]){
  const outputs=[];for(const scale of [1,10]){const option=chartOption({kind:'matrix_heatmap'},{kind:'matrix_heatmap',extended:true,data:values.map((value,i)=>({x:String(i),group:'G',value:value*scale}))}),chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:400,height:250});try{chart.setOption(option);outputs.push(values.map((_,dataIndex)=>chart.getVisual({seriesIndex:0,dataIndex},'color')));if(values.every(value=>value===0))assert.deepEqual([option.visualMap.min,option.visualMap.max],[0,1]);}finally{chart.dispose();}}assert.deepEqual(outputs[1],outputs[0]);
 }
 const row={x:'B',group:'G',value:null,value_status:'overflow',value_text:'3.2e308'},selection={conditions:[{column:'Category',operator:'in',values:['B']}]},option=chartOption({kind:'matrix_heatmap'},{kind:'matrix_heatmap',extended:true,data:[{x:'A',group:'G',value:-1.6e308},row,{x:'C',group:'G',value:1.6e308}],selections:[undefined,selection]}),chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:400,height:250});try{chart.setOption(option);assert.equal(option.series[0].data[1].value[4],null);assert.equal(chart.getVisual({seriesIndex:0,dataIndex:1},'color'),undefined);assert.equal(option.series[0].data[1].sourceRow,row);assert.equal(option.series[0].data[1].sourceRow.value_status,'overflow');assert.equal(option.series[0].data[1].linkedSelection,selection);}finally{chart.dispose();}
});

test('production matrix visual-map labels distinguish subunit values instead of formatting each as zero',()=>{
 for(const values of [[-.16,0,.16],[-1e-100,0,1e-100],[.2,.2],[-.2,-.2],[0,0]]){
  const option=chartOption({kind:'matrix_heatmap'},{kind:'matrix_heatmap',extended:true,data:values.map((value,i)=>({x:String(i),group:'G',value}))}),chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:400,height:250});try{chart.setOption(option);const model=chart.getModel().getComponent('visualMap'),labels=[option.visualMap.min,0,option.visualMap.max].map(value=>model.formatValueText(value));assert.equal(labels[1],'0');assert.notEqual(labels[0],labels[2]);if(values[0]<0&&values.at(-1)>0)assert.equal(new Set(labels).size,3);if(values[0]===-1e-100)assert.deepEqual(labels,['-1e-100','0','1e-100']);const interval=model.formatValueText([option.visualMap.min,option.visualMap.max]);assert.ok(interval.includes(labels[0])&&interval.includes(labels[2]));}finally{chart.dispose();}
 }
});

test('repeated axis ticks reuse number formatting without changing compact labels',()=>{
 const option=chartOption({kind:'bar',x:'group',y:'value'},{data:[{label:'A',value:1000}]});
 const format=option.yAxis.axisLabel.formatter,Native=Intl.NumberFormat;
 Intl.NumberFormat=class {constructor(){throw Error('Axis ticks must reuse the formatter');}};
 try {for(const value of [0,1,12.345,1000,1e9,-1e9])assert.equal(format(value),new Native('en',{notation:'compact',maximumFractionDigits:2}).format(value));}finally{Intl.NumberFormat=Native;}
});

test('correlation heatmap keeps r as the color dimension and exposes pairwise n in cells',()=>{
 const payload={kind:'heatmap',correlation_matrix:true,labels:['a','b'],data:[[0,0,1,10],[1,0,.25,7],[0,1,.25,7],[1,1,1,9]]};
 const option=chartOption({kind:'heatmap'},payload);
 assert.equal(option.visualMap.dimension,2);
 assert.match(option.tooltip.formatter({value:[1,0,.25,7]}),/r: 0\.250[\s\S]*n: 7/);
 assert.match(option.series[0].label.formatter({value:[1,0,.25,7]}),/0\.25[\s\S]*n=7/);
});

test('saved legacy correlation results derive pairwise counts from their recorded count table',()=>{
 const result={method:'correlation',plot:{kind:'heatmap',labels:['a','b'],data:[[0,0,1],[1,0,.4],[0,1,.4],[1,1,1]]},tables:[{title:'상관계수',columns:['column','a','b'],rows:[{column:'a',a:1,b:.4},{column:'b',a:.4,b:1}]},{title:'Pairwise observation counts',columns:['column','a','b'],rows:[{column:'a',a:12,b:8},{column:'b',a:8,b:10}]}]};
 assert.deepEqual(correlationPlot(result).data,[[0,0,1,12],[1,0,.4,8],[0,1,.4,8],[1,1,1,10]]);
 assert.equal(correlationPlot(result).correlation_matrix,true);
 assert.equal(correlationCellText(result,result.tables[0],'b',.4,{column:'a'},value=>Number(value).toFixed(2)),'0.40 (n=8)');
 assert.equal(correlationCellText(result,result.tables[0],'a',null,{column:'a'},value=>String(value)),'— (n=12)');
});

test('scatter and bubble exports identify only actual samples and preserve grouped data',()=>{
 const rows=[{x:1,y:2,size:3,group:'A'},{x:2,y:3,size:4,group:'B'}];
 for(const kind of ['scatter','bubble']){
  for(const compact of [true,false]){
   for(const [point_mode,truncated,expected] of [['sample',true,true],['sample',false,false],['full',false,false],[undefined,true,false]]){
    const config={kind,x:'visits',y:'sales',color:'#3569ae'};
    const result={kind,source_rows:15,point_mode,truncated,data:rows,x_axis_type:'value'};
    const option=chartOption(config,result,false,compact,{translate:s=>s==='Sampled points: {0}'?'표본 점 {0}개':s});
    assert.deepEqual(option.series.map(s=>s.name),['A','B']);
    if(point_mode){
     assert.equal(option.legend.formatter('전체'),'sales');
     assert.equal(option.legend.formatter('A'),'A');
     assert.equal(chartOption({...config,group:'city'},result,false,compact).legend.formatter,undefined);
    }
    const view=echarts.init(null,null,{renderer:'svg',ssr:true,width:360,height:240});
    try{
     view.setOption(option);
     assert.equal(view.renderToSVGString().includes('표본 점 2개'),expected);
     assert.equal(option.aria?.label?.general?.withoutTitle?.includes('표본 점 2개')||false,expected);
    }finally{view.dispose();}
   }
  }
 }
});

test('horizontal value ranking starts at the top and preserves each bar selection',()=>{
 const data=[{x:'A',label:'A',value:500},{x:'B',label:'B',value:200}];
 const selections=data.map(row=>({conditions:[{column:'product',operator:'in',values:[row.x]}]}));
 for(const extended of [false,true]){
   const option=chartOption({kind:'horizontal',x:'product',y:'amount',sort_by:'value'},{kind:'horizontal',extended,data,selections},true);
   assert.equal(option.yAxis.inverse,true);
   assert.deepEqual(option.yAxis.data,['A','B']);
   assert.deepEqual(option.series[0].data.map(point=>point.linkedSelection),selections);
 }
});

test('combo can replace its bars with selectable points while retaining a separate line measure',()=>{
 const data=[{x:1,label:'1',value:200,secondary:5},{x:2,label:'2',value:300,secondary:7}];
 const selections=data.map(row=>({conditions:[{column:'day',operator:'in',values:[row.x]}]}));
 const payload={kind:'combo',extended:true,x_axis_type:'value',data,selections};
 const config={kind:'combo',x:'day',y:'sales',secondary_y:'returns'};
 for(const points of [false,true]){
   const option=chartOption({...config,presentation:{combo_points:points}},payload,true);
   assert.deepEqual(option.series.map(series=>series.type),[points?'scatter':'bar','line']);
   assert.equal(option.series[1].yAxisIndex,1);
   assert.deepEqual(option.series[0].data.map(point=>point.value),[[1,200],[2,300]]);
   assert.deepEqual(option.series[1].data.map(point=>point.value),[[1,5],[2,7]]);
   assert.deepEqual(option.series[0].data.map(point=>point.linkedSelection),selections);
 }
});

test('real native aggregate bar options support persisted average annotations',async()=>{
 const compile=async path=>ts.transpileModule(await readFile(new URL(path,import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
 const url=js=>'data:text/javascript;base64,'+Buffer.from(js).toString('base64');
 const limits=url(await compile('../../src/features/analytics/analysisAxisLimits.ts'));
 const presentation=url((await compile('../../src/features/charts/chartPresentation.ts')).replace('../analytics/analysisAxisLimits',limits));
 const {applyChartPresentation}=await import(presentation);
 for(const kind of ['bar','horizontal']){
  const config={kind,x:'product',y:'amount',aggregation:'sum',sort_by:'value',presentation:{bar_average_line:true}};
  const payload={kind,extended:true,source_rows:3,x_axis_type:'category',data:[{x:'A',label:'A',value:500},{x:'B',label:'B',value:200}]};
  const option=applyChartPresentation(chartOption(config,payload),config.presentation,kind);
  assert.equal(option.series.at(-1).id,'prism-bar-average-line');
  assert.equal(option.series.at(-1).markLine.data[0][kind==='horizontal'?'xAxis':'yAxis'],350);
 }
});

for(const family of ['bump','ecdf','mosaic','components','gantt'])test(`${family} partitions series in one pass and retains original row identities`,()=>{
 const key=family==='gantt'?'resource':'group',groupCount=family==='gantt'?20:100;
 let reads=0;
 const rows=Array.from({length:6000},(_,i)=>new Proxy({
   x:i,value:i/6000,rank:i%7+1,group:'G'+i%groupCount,resource:'G'+i%groupCount,
   start:i,end:i+1,lane:i,label:String(i),x0:0,x1:1,y0:0,y1:1,zero_area:family==='mosaic'&&i===groupCount,
 },{get(row,property){if(property===key)reads++;return row[property];}}));
 const selections=rows.map((_,i)=>({conditions:[{column:'id',operator:'in',values:[String(i)]}]}));
 const kind=family==='components'?'multi_line':family;
 const payload={data:rows,selections,...(family==='components'?{coordinate_space:'engineering-scaled component values'}:{}),...(family==='gantt'?{gantt:{resource_column:'resource'}}:{})};
 const option=chartOption({kind,x:'x',y:'value'},payload);
 // Mosaic includes a final annotation series in addition to its category series.
 const series=option.series.slice(0,groupCount);
 assert.equal(series.length,groupCount);
 assert.ok(reads<rows.length*5,`${reads} group reads for ${rows.length} rows`);
 for(let group=0;group<groupCount;group++){
   const sourceIndices=Array.from({length:rows.length/groupCount},(_,i)=>i*groupCount+group).filter(i=>!(family==='mosaic'&&i===groupCount));
   assert.equal(series[group].data.length,sourceIndices.length);
   for(let j=0;j<sourceIndices.length;j++){
     const index=sourceIndices[j],datum=series[group].data[j];
     assert.equal(datum[{bump:'bumpRow',ecdf:'distributionRow',mosaic:'mosaicRow',components:'componentRow',gantt:'ganttRow'}[family]],rows[index]);
     if(family!=='components')assert.equal(datum.linkedSelection,selections[index]);
     if(family==='gantt')assert.equal(datum.value[3],index);
   }
 }
});
