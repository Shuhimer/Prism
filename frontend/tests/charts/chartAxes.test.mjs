import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import ts from 'typescript';
import * as echarts from 'echarts';
const source = await readFile(new URL('../../src/features/charts/chartOptions.ts', import.meta.url), 'utf8');
const extended=ts.transpileModule(await readFile(new URL('../../src/features/charts/extendedOptions.ts',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const js = ts.transpileModule(source.replace("'./extendedOptions'", `'data:text/javascript;base64,${Buffer.from(extended).toString('base64')}'`), { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText;
const { chartOption } = await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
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
