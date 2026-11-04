import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import ts from 'typescript';
const source = await readFile(new URL('../../src/features/charts/GpuScatter.ts', import.meta.url), 'utf8');
const js = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText;
const { gpuScatterEligible, GpuScatter, originalChartOption, isSoftwareRenderer } = await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
const option = count => ({ series: [{type:'scatter',data:Array.from({length:count},(_,i)=>({value:[i,i],linkedSelection:{conditions:[{column:'x',values:[i]}]}})),itemStyle:{color:'#ff0099',opacity:.72}}] });
test('GPU threshold applies only to scatter and yields to selection/brush', () => {
  assert.equal(gpuScatterEligible(option(999)),false);
  assert.equal(gpuScatterEligible(option(100),false,1),true);
  assert.equal(gpuScatterEligible(option(100),true,1),false);
  assert.equal(gpuScatterEligible(option(1000)),true);
  assert.equal(gpuScatterEligible(option(5000),true),false);
  assert.equal(gpuScatterEligible({series:[...option(1000).series,{type:'bar',data:[]}]}),false);
});
test('small charts allocate no WebGL context; unavailable GPU keeps original colors and hit data', () => {
  let contexts=0;
  const canvas={style:{},setAttribute(){},addEventListener(){},removeEventListener(){},remove(){},getContext(){contexts++;return null;}};
  globalThis.document={createElement(){return canvas;}};
  const chart={on(){},off(){},getOption(){return {dataZoom:[{start:25,end:75}]};}};
  const host={dataset:{},appendChild(){}};
  const gpu=new GpuScatter(chart,host);
  const small=option(100),large=option(5000);
  assert.equal(gpu.apply(small),small);assert.equal(contexts,0);
  assert.equal(gpu.apply(large),large);assert.equal(contexts,1);assert.equal(host.dataset.renderer,'canvas');
  assert.equal(originalChartOption(chart).series,large.series);
  assert.deepEqual(originalChartOption(chart).dataZoom,[{start:25,end:75}]);
  gpu.dispose();delete globalThis.document;
});

test('automatic selection identifies software renderers without rejecting hardware names', () => {
  for (const name of ['ANGLE (Google, Vulkan SwiftShader)', 'llvmpipe (LLVM 15)', 'softpipe', 'Software Rasterizer']) assert.equal(isSoftwareRenderer(name), true);
  assert.equal(isSoftwareRenderer('ANGLE (NVIDIA RTX)'), false);
});

test('geo and scatter matrices stay on their own coordinate systems',()=>{
 for(const extra of [{coordinateSystem:'geo'},{xAxisIndex:1},{yAxisIndex:1}])assert.equal(gpuScatterEligible({series:[{...option(1000).series[0],...extra}]}),false);
});
