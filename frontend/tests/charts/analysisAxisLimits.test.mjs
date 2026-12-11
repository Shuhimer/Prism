import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import ts from '@typescript/typescript6';
import * as echarts from 'echarts';

const source = await readFile(new URL('../../src/features/analytics/analysisAxisLimits.ts', import.meta.url), 'utf8');
const js = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText;
const { analysisAxisOption, editablePlotAxes, paddedAxisExtent } = await import('data:text/javascript;base64,' + Buffer.from(js).toString('base64'));

function withChart(run) {
  const chart = echarts.init(null, null, { renderer: 'svg', ssr: true, width: 640, height: 400 });
  function extent(dimension) {
    return chart.getModel().getComponent(`${dimension}Axis`).axis.scale.getExtent();
  }
  try { run(chart, extent); } finally { chart.dispose(); }
}

test('analysis bars, lines and scatter default to padded data ranges around 100,000–110,000', () => {
  const data = [[100000, 100000], [105000, null], [110000, 110000]];
  for (const kind of ['bar', 'line', 'scatter', 'area']) withChart((chart, extent) => {
    const option = {
      xAxis: { type: 'value' }, yAxis: { type: 'value' },
      series: [{ type: kind === 'area' ? 'line' : kind, ...(kind === 'area' ? { areaStyle: {} } : {}), data }],
    };
    const rendered = analysisAxisOption(option, { kind }, {}, 'en');
    chart.setOption(rendered);
    assert.deepEqual(extent('x'), [99500, 110500], kind);
    assert.deepEqual(extent('y'), [99500, 110500], kind);
    const svg = chart.renderToSVGString();
    assert.match(svg, /100,000/);
    assert.doesNotMatch(svg, /NaN|Infinity/);
    assert.equal(rendered.series[0].data[1][1], null);
    assert.equal(rendered.series, option.series);
  });
});

test('horizontal quantitative bars preserve category order with a padded measurement axis', () => {
  withChart((chart, extent) => {
    const option = {
      xAxis: { type: 'value' }, yAxis: { type: 'category', data: ['First', 'Second'] },
      series: [{ type: 'bar', data: [100000, 110000] }],
    };
    const rendered = analysisAxisOption(option, { kind: 'horizontal' }, {}, 'en');
    chart.setOption(rendered);
    assert.deepEqual(extent('x'), [99500, 110500]);
    assert.equal(rendered.yAxis, option.yAxis);
  });
});

test('manual limits apply independently and reset to automatic limits', () => {
  const option = { xAxis: { type: 'value' }, yAxis: { type: 'value' }, series: [{ type: 'scatter', data: [[100000, 100000], [110000, 110000]] }] };
  const plot = { kind: 'scatter' };
  withChart((chart, extent) => {
    chart.setOption(analysisAxisOption(option, plot, { x: { min: 102500 }, y: { min: 103000, max: 109000 } }, 'en'));
    assert.deepEqual(extent('x'), [102500, 110500]);
    assert.deepEqual(extent('y'), [103000, 109000]);
    chart.setOption(analysisAxisOption(option, plot, { y: { max: 20000 } }, 'en'), { notMerge: true });
    assert.deepEqual(extent('x'), [99500, 110500]);
    assert.deepEqual(extent('y'), [19000, 20000]);
    chart.setOption(analysisAxisOption(option, plot, {}, 'en'), { notMerge: true });
    assert.deepEqual(extent('y'), [99500, 110500]);
  });
});

test('analysis extents include real zeroes, encoded endpoints, and constant data', () => {
  assert.deepEqual(paddedAxisExtent({ min: 0, max: 0 }, 'value'), { min: -1, max: 1 });
  assert.equal(paddedAxisExtent({ min: Infinity, max: -Infinity }, 'value'), undefined);
  withChart((chart, extent) => {
    const option = {
      xAxis: { type: 'category', data: ['A', 'B'] }, yAxis: { type: 'value' },
      series: [{ type: 'custom', renderItem: () => undefined, encode: { x: 0, y: [1, 2, 3] }, data: [[0, 0, 110000, 105000], [1, 100000, 120000, 108000]] }],
    };
    assert.deepEqual(editablePlotAxes(option), { y: 'value' });
    const rendered = analysisAxisOption(option, { kind: 'interval' }, {}, 'en');
    assert.equal(rendered.xAxis, option.xAxis);
    chart.setOption(rendered);
    assert.deepEqual(extent('y'), [-6000, 126000]);
  });
});

test('intrinsic probability axes, frequency baselines and hidden strips keep their scale', () => {
  const option = {
    xAxis: { type: 'value', min: 100000, max: 110000 },
    yAxis: { type: 'value', min: 0, max: 1 },
    series: [{ type: 'line', data: [[100000, .2], [110000, .9]] }],
  };
  withChart((chart, extent) => {
    chart.setOption(analysisAxisOption(option, { kind: 'ecdf' }, {}, 'en'));
    assert.deepEqual(extent('x'), [99500, 110500]);
    assert.deepEqual(extent('y'), [0, 1]);
  });
  withChart((chart, extent) => {
    chart.setOption(analysisAxisOption({
      xAxis: { type: 'category', data: ['A', 'B'] }, yAxis: { type: 'value' },
      series: [{ type: 'bar', data: [100000, 110000] }],
    }, { kind: 'histogram' }, {}, 'en'));
    assert.equal(extent('y')[0], 0);
  });
  assert.deepEqual(editablePlotAxes({ xAxis: { type: 'value' }, yAxis: { type: 'value', axisLabel: { show: false }, min: -1, max: 1 } }), { x: 'value' });
});

test('temporal axes keep their time scale and support epoch-based bounds', () => {
  const start = Date.UTC(2026, 0, 1);
  const option = {
    xAxis: { type: 'time' }, yAxis: { type: 'value' },
    series: [{ type: 'line', data: [[start, 100000], [start + 86400000, 110000]] }],
  };
  withChart((chart, extent) => {
    const rendered = analysisAxisOption(option, { kind: 'line' }, { x: { max: start + 43200000 } }, 'en');
    assert.equal(rendered.xAxis.type, 'time');
    chart.setOption(rendered);
    assert.deepEqual(extent('x'), [start - 4320000, start + 43200000]);
  });
});

test('response heatmaps and 3D meshes crop to their own numeric X/Y limits', async () => {
  const { createElement } = await import('react');
  const { renderToStaticMarkup } = await import('react-dom/server');
  const moduleURL = code => 'data:text/javascript;base64,' + Buffer.from(code).toString('base64');
  const surfaceSource = await readFile(new URL('../../src/features/analytics/ResponseSurface.tsx', import.meta.url), 'utf8');
  const surfaceJS = ts.transpileModule(surfaceSource, { compilerOptions: {
    module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX,
  } }).outputText
    .replace("'./analysisAxisLimits'", JSON.stringify(moduleURL(js)))
    .replace("'./inputSupport'", JSON.stringify(moduleURL('export const jointSupportNote = ""; export const supportLabel = value => value;')))
    .replace("'../../i18n'", JSON.stringify(moduleURL('export const t = value => value;')))
    .replace("'../../api'", JSON.stringify(moduleURL('export const number = String;')))
    .replace("'react'", JSON.stringify(new URL('../../node_modules/react/index.js', import.meta.url).href))
    .replace('"react/jsx-runtime"', JSON.stringify(new URL('../../node_modules/react/jsx-runtime.js', import.meta.url).href));
  const { ResponseSurface } = await import(moduleURL(surfaceJS));
  const xs = [100000, 105000, 110000], ys = [100000, 105000, 110000];
  const data = {
    xs, ys, x_label: 'X', y_label: 'Y', value_label: 'Prediction',
    minimum: 200000, maximum: 220000,
    cells: ys.flatMap(y => xs.map(x => ({ x, y, value: x + y }))),
  };
  for (const [display, pattern, autoCount, cropCount] of [['heatmap', /<rect /g, 9, 4], ['surface', /<polygon /g, 4, 1]]) {
    const draw = limits => renderToStaticMarkup(createElement(ResponseSurface, { data: { ...data, display }, limits }));
    const auto = draw({});
    assert.match(auto, /99500/);
    assert.match(auto, /110500/);
    assert.equal(auto.match(pattern).length, autoCount);
    const cropped = draw({ x: { min: 105000 }, y: { min: 105000 } });
    assert.equal(cropped.match(pattern).length, cropCount);
    assert.doesNotMatch(cropped, /NaN|Infinity/);
  }
});

test('automatic numeric labels round padded endpoints without changing chart values', () => {
  const data = [[-3, -2], [3, 6.200 + 0.0001]];
  const option = { xAxis: { type: 'value' }, yAxis: { type: 'value' }, series: [{ type: 'scatter', data }] };
  withChart(chart => {
    const rendered = analysisAxisOption(option, { kind: 'qq' }, {}, 'en');
    chart.setOption(rendered);
    const svg = chart.renderToSVGString();
    assert.doesNotMatch(svg, /6\.610105|6\.61010/);
    assert.match(svg, /6\.61/);
    assert.equal(rendered.series[0].data, data);
  });
});

test('axis formatting respects ranges, offsets, locale, explicit limits and custom labels', () => {
  const option = { xAxis: { type: 'value' }, yAxis: { type: 'value' }, series: [{ type: 'scatter', data: [[0, 0], [1, 1]] }] };
  for (const [min, max, values] of [
    [1000000000.001, 1000000000.009, [1000000000.002, 1000000000.003]],
    [1e-10, 9e-10, [2e-10, 3e-10]],
    [1e15, 1e15 + 100, [1e15 + 20, 1e15 + 40]],
  ]) {
    const rendered = analysisAxisOption(option, { kind: 'scatter' }, { y: { min, max } }, 'en');
    const format = rendered.yAxis.axisLabel.formatter;
    assert.notEqual(format(values[0]), format(values[1]));
    assert.equal(rendered.yAxis.min, min);
    assert.equal(rendered.yAxis.max, max);
  }
  const de = analysisAxisOption(option, { kind: 'scatter' }, { y: { min: 0, max: 10 } }, 'de');
  assert.equal(de.yAxis.axisLabel.formatter(1.25), '1,25');
  const formatter = value => `custom ${value}`;
  const custom = { ...option, yAxis: { type: 'value', axisLabel: { formatter } } };
  assert.equal(analysisAxisOption(custom, { kind: 'scatter' }, {}, 'en').yAxis.axisLabel.formatter, formatter);
  const time = { ...option, xAxis: { type: 'time', axisLabel: { formatter: '{yyyy}' } } };
  assert.equal(analysisAxisOption(time, { kind: 'scatter' }, {}, 'en').xAxis.axisLabel.formatter, '{yyyy}');
});
