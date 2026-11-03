import {resolveI18n} from '../i18n-loader.mjs';
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import ts from 'typescript';
import * as echarts from 'echarts';
const source = await readFile(new URL('../../src/features/charts/ChartView.tsx', import.meta.url), 'utf8');
const isolated = source.slice(source.indexOf('const palette'), source.indexOf('export function ChartView'));
const js = ts.transpileModule("import {t,tr,locale} from './i18n';\n"+isolated, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText;
const { chartOption } = await import(`data:text/javascript;base64,${Buffer.from(resolveI18n(js)).toString('base64')}`);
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
