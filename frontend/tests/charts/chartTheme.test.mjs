import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source = await readFile(new URL('../../src/features/charts/chartTheme.ts', import.meta.url), 'utf8');
const js = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText;
const { themedChartOption, chartExportOptions } = await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
const dark = { surface: '#182030', mutedSurface: '#202b40', text: '#eef2ff', muted: '#aabbcc', border: '#3b4a60', accent: '#a999ff' };
const light = { surface: '#ffffff', mutedSurface: '#f5f6fa', text: '#202030', muted: '#556677', border: '#ddeeff', accent: '#6655cc' };
test('themes all chart furniture without changing data, formatters, selections or chosen colors', () => {
  const formatter = value => `${value} units`;
  const data = [{ value: 4, linkedSelection: { conditions: [{ column: 'city', values: ['Seoul'] }] }, itemStyle: { color: '#123456' } }];
  const option = { color: ['#ff0099'], xAxis: [{ type: 'category', axisLabel: { formatter } }], yAxis: { type: 'value' }, grid: {}, tooltip: { trigger: 'item' }, legend: { selected: { A: false } }, radar: {}, visualMap: { inRange: { color: ['red', 'blue'] } }, dataZoom: [{ start: 20, end: 80 }], series: [{ type: 'pie', itemStyle: { color: '#abcdef', borderColor: 'white' }, data }, { type: 'heatmap', label: { formatter }, data }] };
  const themed = themedChartOption(option, dark);
  assert.equal(themed.backgroundColor, dark.surface);
  assert.equal(themed.xAxis[0].axisLabel.color, dark.muted);
  assert.equal(themed.xAxis[0].axisLabel.formatter, formatter);
  assert.equal(themed.yAxis.splitLine.lineStyle.color, dark.border);
  assert.equal(themed.legend.textStyle.color, dark.text);
  assert.equal(themed.legend.selected.A, false);
  assert.equal(themed.tooltip.backgroundColor, dark.surface);
  assert.equal(themed.radar.axisName.color, dark.muted);
  assert.deepEqual(themed.radar.splitArea.areaStyle.color, [dark.surface, dark.mutedSurface]);
  assert.equal(themed.visualMap.textStyle.color, dark.text);
  assert.deepEqual(themed.visualMap.inRange.color, ['red', 'blue']);
  assert.equal(themed.dataZoom[0].start, 20);
  assert.equal(themed.dataZoom[0].backgroundColor, dark.mutedSurface);
  assert.equal(themed.series[0].itemStyle.color, '#abcdef');
  assert.equal(themed.series[0].itemStyle.borderColor, dark.surface);
  assert.equal(themed.series[0].data, data);
  assert.equal(themed.series[1].label.formatter, formatter);
  assert.equal(themed.series[1].label.textBorderWidth, 2);
  assert.deepEqual(themed.color, ['#ff0099']);
  assert.equal(option.series[0].itemStyle.borderColor, 'white');
  assert.equal(option.xAxis[0].axisLabel.color, undefined);
  const restored = themedChartOption(themed, light);
  assert.equal(restored.tooltip.backgroundColor, light.surface);
  assert.equal(restored.series[0].itemStyle.borderColor, light.surface);
  assert.equal(restored.dataZoom[0].end, 80);
});
test('PNG export and SVG option use the current chart surface for both themes', () => {
  for (const theme of [light, dark]) {
    assert.equal(chartExportOptions(theme).backgroundColor, themedChartOption({}, theme).backgroundColor);
    assert.equal(chartExportOptions(theme).pixelRatio, 2);
  }
});

test('decorative chart grids use quiet separators while axes retain control contrast', () => {
  const result = themedChartOption({xAxis: {type: 'value'}, yAxis: {type: 'value'}}, {...dark, grid: '#3a3a3a'});
  assert.equal(result.yAxis.splitLine.lineStyle.color, '#3a3a3a');
  assert.equal(result.yAxis.axisLine.lineStyle.color, dark.border);
});
test('unavailable diagnostic text follows actual foreground theme without recoloring shape glyphs',()=>{const source={graphic:[{type:'text',style:{text:'PACF unavailable',fill:'#8b9aaf'}},{type:'rect',style:{fill:'#123456'}}]};for(const theme of [dark,light]){const output=themedChartOption(source,theme);assert.equal(output.graphic[0].style.fill,theme.text);assert.equal(output.graphic[1].style.fill,'#123456');}assert.equal(source.graphic[0].style.fill,'#8b9aaf');});

test('manual and average reference annotations follow light and dark theme without mutating source',()=>{
 const formatter=()=> 'Average (displayed bars) · 12';
 const source={series:['prism-reference-line','prism-bar-average-line'].map(id=>({id,type:'scatter',data:[],markLine:{lineStyle:{type:'dotted'},label:{formatter,backgroundColor:'#fff'},data:[{yAxis:12}]}}))};
 for(const theme of [light,dark]){
  const option=themedChartOption(source,theme);
  for(const [index,series] of option.series.entries()){
   assert.equal(series.markLine.lineStyle.color,theme.text);
   assert.equal(series.markLine.label.color,theme.text);
   assert.equal(series.markLine.label.backgroundColor,theme.surface);
   assert.equal(series.markLine.label.formatter,formatter);
   assert.equal(series.markLine.lineStyle.type,'dotted');
   assert.equal(series.markLine.data,source.series[index].markLine.data);
  }
 }
 assert.equal(source.series[1].markLine.label.backgroundColor,'#fff');
 assert.equal(source.series[1].markLine.lineStyle.color,undefined);
});
