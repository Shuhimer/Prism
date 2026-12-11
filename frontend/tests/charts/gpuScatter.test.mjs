import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import ts from '@typescript/typescript6';
const frameSource=await readFile(new URL('../../src/lib/async/frameTask.ts',import.meta.url),'utf8');
const frameURL='data:text/javascript;base64,'+Buffer.from(ts.transpileModule(frameSource,{compilerOptions:{module:ts.ModuleKind.ESNext}}).outputText).toString('base64');
const source = (await readFile(new URL('../../src/features/charts/GpuScatter.ts', import.meta.url), 'utf8')).replace("'../../lib/async/frameTask'",JSON.stringify(frameURL));
const js = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText;
const { legendSelections, gpuScatterEligible, GpuScatter, originalChartOption, isSoftwareRenderer, scatterAccess, fastCanvasOption, FAST_CANVAS_THRESHOLD } = await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
const option = count => ({ series: [{type:'scatter',data:Array.from({length:count},(_,i)=>({value:[i,i],linkedSelection:{conditions:[{column:'x',values:[i]}]}})),itemStyle:{color:'#ff0099',opacity:.72}}] });
test('GPU threshold applies only to scatter and yields to selection/brush', () => {
  assert.equal(gpuScatterEligible(option(999)),false);
  assert.equal(gpuScatterEligible(option(100),false,1),true);
  assert.equal(gpuScatterEligible(option(100),true,1),false);
  assert.equal(gpuScatterEligible(option(1000)),true);
  assert.equal(gpuScatterEligible(option(5000),true),false);
  assert.equal(gpuScatterEligible({series:[...option(1000).series,{type:'bar',data:[]}]}),false);
  const overlay={type:'line',silent:true,showSymbol:false,z:1,data:[[1,2],[3,4]]};
  assert.equal(gpuScatterEligible({series:[...option(999).series,overlay]}),false);
  assert.equal(gpuScatterEligible({series:[...option(1000).series,overlay]}),true);
  assert.equal(gpuScatterEligible({series:[...option(1000).series,{...overlay,silent:false}]}),false);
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

test('renderer-only updates replay options only when the actual renderer changes', () => {
  const savedDocument = globalThis.document;
  let rendererReads = 0, optionReads = 0;
  const gl = {
    getExtension(){return null;},
    getParameter(){rendererReads++;return 'SwiftShader';},
    createShader(){return {};}, shaderSource(){}, compileShader(){}, getShaderParameter(){return true;}, deleteShader(){},
    createProgram(){return {};}, attachShader(){}, linkProgram(){}, getProgramParameter(){return true;}, createBuffer(){return {};},
    deleteProgram(){}, deleteBuffer(){},
  };
  const canvas = {style:{}, setAttribute(){}, addEventListener(){}, removeEventListener(){}, remove(){}, getContext(){return gl;}};
  globalThis.document = {createElement(){return canvas;}};
  const current = {dataZoom:[{start:25,end:75}],legend:[{selected:{sample:false}}]};
  const chart = {on(){}, off(){}, getOption(){optionReads++;return current;}};
  const host = {dataset:{}, appendChild(){}};
  const gpu = new GpuScatter(chart,host);
  const original = option(5000);
  try {
    assert.equal(gpu.apply(original),original);
    assert.equal(host.dataset.renderer,'canvas');
    assert.equal(gpu.updateRenderer(true,'auto'),null);
    assert.equal(gpu.updateRenderer(false,'auto'),null);
    assert.equal(gpu.updateRenderer(false,'canvas'),null);
    assert.equal(rendererReads,1);
    assert.equal(optionReads,0);

    const webgl = gpu.updateRenderer(false,'webgl');
    assert.equal(host.dataset.renderer,'webgl');
    assert.equal(webgl.series[0].itemStyle.opacity,0);
    assert.equal(webgl.series[0].data,original.series[0].data);
    assert.equal(webgl.dataZoom,current.dataZoom);
    assert.equal(webgl.legend,current.legend);
    assert.equal(gpu.updateRenderer(false,'webgl'),null);

    const brushed = gpu.updateRenderer(true,'webgl');
    assert.equal(host.dataset.renderer,'canvas');
    assert.equal(brushed.series,original.series);
    assert.equal(gpu.updateRenderer(true,'webgl'),null);
    assert.equal(optionReads,2);
  } finally {
    gpu.dispose();
    if (savedDocument === undefined) delete globalThis.document;
    else globalThis.document = savedDocument;
  }
});

test('geo and scatter matrices stay on their own coordinate systems',()=>{
 for(const extra of [{coordinateSystem:'geo'},{xAxisIndex:1},{yAxisIndex:1}])assert.equal(gpuScatterEligible({series:[{...option(1000).series[0],...extra}]}),false);
});

test('large scatter reuses geometry and repaints only changed hover pixels', () => {
  const saved = { document: globalThis.document, window: globalThis.window, getComputedStyle: globalThis.getComputedStyle,requestAnimationFrame:globalThis.requestAnimationFrame,cancelAnimationFrame:globalThis.cancelAnimationFrame };
  const handlers = {}, uploads = [], patches = [], paints = [];
  const frames=new Map();let frameId=0;globalThis.requestAnimationFrame=cb=>{frames.set(++frameId,cb);return frameId;};globalThis.cancelAnimationFrame=id=>frames.delete(id);const paint=()=>{const pending=[...frames.values()];frames.clear();pending.forEach(fn=>fn(0));};
  let conversions = 0, optionReads = 0, canvases = 0, width = 100, parameterReads=0, attributeReads=0, uniformReads=0;
  let visible = true, scissor = null, scissorEnabled = false;
  const ctx = {clearRect(){},fillRect(){},getImageData(){return {data:new Uint8ClampedArray([255,0,153,255])};}};
  const canvas = () => ({style:{},width:0,height:0,setAttribute(){},addEventListener(){},removeEventListener(){},remove(){},getContext(){return ctx;}});
  globalThis.document = { createElement(){canvases++;return canvas();}, documentElement:{} };
  globalThis.window = {devicePixelRatio:1};
  globalThis.getComputedStyle = () => ({getPropertyValue(){return '#737b91';}});
  const chart = {
    on(name,fn){handlers[name]=fn;},off(){},getWidth(){return width;},getHeight(){return 100;},
    getOption(){optionReads++;return {legend:[{selected:{sample:visible}}]};},
    convertToPixel(_finder,value){conversions++;return value;},
    containPixel(){throw Error('fast path should clip directly');},getVisual(){throw Error('fast path should read indexed visuals');},
    getModel(){return {getSeriesByIndex(){return {
      coordinateSystem:{type:'cartesian2d',_transform:[1,0,0,1,0,0],getAxis:()=>({scale:{type:'interval',getExtent:()=>[0,100]}}),getArea:()=>({x:0,y:0,width:100,height:100})},
      getData:()=>({indexOfRawIndex:i=>i,getVisual:()=> 'fill',getItemVisual:()=>({fill:'#ff0099'})}),
    };}};},
  };
  const gl = new Proxy({
    SCISSOR_TEST:1,
    scissor(...bounds){scissor=bounds;},enable(state){if(state===1)scissorEnabled=true;},disable(state){if(state===1)scissorEnabled=false;},
    drawArrays(_mode,_first,count){paints.push({count,scissor:scissorEnabled?scissor:null});},
    getParameter(){parameterReads++;return [1,64];},getAttribLocation(){attributeReads++;return 0;},getUniformLocation(){uniformReads++;return null;},bufferData(_target,vertices){uploads.push(vertices.slice());},
    bufferSubData(_target,offset,value){patches.push([offset,...value]);},getExtension(){return null;},
  }, {get(target,key){return key in target ? target[key] : ()=>{};}});
  const host={dataset:{},appendChild(){}};
  const gpu=new GpuScatter(chart,host);
  gpu.gl=gl;gpu.program={};gpu.buffer={};
  try {
    const count=100000;
    const data=Array.from({length:count},(_,i)=>i===1?[95,80]:[i===0?-1:10,20]);
    const overlay={type:'line',silent:true,showSymbol:false,z:1,data:[[10,20],[30,40]]};
    const original={series:[{type:'scatter',name:'sample',data,symbolSize:8,itemStyle:{opacity:.6}},overlay]};
    const mixed=gpu.apply(original,false,'webgl');
    assert.equal(mixed.series[1],overlay);
    handlers.finished();
    assert.equal(uploads.length,1);
    assert.equal(uploads[0].length,(count-1)*7);
    assert.deepEqual(paints,[{count:count-1,scissor:null}]);
    assert.equal(conversions,3);
    assert.equal(optionReads,1);
    handlers.mouseover({seriesIndex:0,dataIndex:0});paint();
    assert.equal(patches.length,0);
    handlers.finished();
    assert.equal(paints.length,1);
    for(let i=0;i<1000;i++)handlers.mouseover({seriesIndex:0,dataIndex:count-1});
    assert.equal(frames.size,1);handlers.finished();paint();
    assert.deepEqual(patches.at(-1),[((count-2)*7+2)*4,11]);
    assert.deepEqual(paints[1],{count:count-1,scissor:[3,73,14,14]});
    handlers.finished();
    assert.equal(paints.length,2);
    handlers.mouseout();paint();
    assert.deepEqual(patches.at(-1),[((count-2)*7+2)*4,8]);
    assert.deepEqual(paints[2],paints[1]);
    handlers.mouseover({seriesIndex:0,dataIndex:count-1});paint();
    handlers.mouseover({seriesIndex:0,dataIndex:1});paint();
    assert.deepEqual(patches.slice(-2),[[((count-2)*7+2)*4,8],[8,11]]);
    assert.deepEqual(paints.at(-1),{count:count-1,scissor:[3,13,97,74]});
    assert.equal(uploads.length,1);
    assert.equal(conversions,3);
    assert.equal(optionReads,1);
    assert.equal(canvases,2);
    const beforeZoom = patches.length;
    handlers.mouseover({seriesIndex:0,dataIndex:count-1});
    assert.equal(frames.size,1);
    handlers.datazoom();
    assert.equal(frames.size,0);
    handlers.finished();
    assert.equal(patches.length,beforeZoom);
    assert.equal(paints.at(-1).scissor,null);
    assert.equal(uploads.length,2);
    assert.equal(conversions,6);
    width=150;handlers.finished();
    assert.equal(uploads.length,3);
    assert.equal(conversions,9);
    globalThis.window.devicePixelRatio=1.001;
    handlers.finished();
    assert.equal(uploads.length,4);
    assert.ok(uploads.at(-1)[2]>8);
    visible=false;handlers.legendselectchanged();handlers.finished();
    assert.deepEqual(paints.at(-1),{count:0,scissor:null});
    handlers.mouseover({seriesIndex:0,dataIndex:count-1});paint();
    assert.equal(patches.length,beforeZoom);
    assert.equal(originalChartOption(chart).series,original.series);
    handlers.mouseout();
    assert.equal(frames.size,1);
    assert.equal(gpu.apply(original,false,'canvas'),original);
    assert.equal(frames.size,0);
    assert.equal(parameterReads,1);assert.equal(attributeReads,3);assert.equal(uniformReads,1);
  } finally {
    gpu.dispose();
    Object.assign(globalThis,saved);
  }
});

test('affine access matches real ECharts numeric/time inverse axes, zoom, resize and indexed colors', async () => {
  const echarts = await import('echarts');
  const chart = echarts.init(null, undefined, {renderer:'svg',ssr:true,width:600,height:400});
  try {
    const epoch=Date.UTC(2025,0,1), day=86400000;
    const data=Array.from({length:100},(_,i)=>({value:[epoch+i*day,i],itemStyle:{color:i%2?'#123456':'#abcdef'}}));
    chart.setOption({animation:false,xAxis:{type:'time',inverse:true},yAxis:{type:'value'},dataZoom:[{type:'inside',xAxisIndex:0}],series:[{type:'scatter',data}]});
    const check=()=>{
      const access=scatterAccess(chart,0);
      assert.equal(typeof access.project,'function');
      assert.equal(typeof access.color,'function');
      for(let i=0;i<data.length;i++){
        const value=data[i].value, pixel=chart.convertToPixel({seriesIndex:0},value);
        const fast=access.project(...value);
        if(chart.containPixel({gridIndex:0},pixel)){
          assert.ok(fast);
          assert.ok(Math.abs(fast[0]-pixel[0])<1e-6);
          assert.ok(Math.abs(fast[1]-pixel[1])<1e-6);
        }else assert.equal(fast,null);
        assert.equal(access.color(i),chart.getVisual({seriesIndex:0,dataIndex:i},'color'));
      }
      return access;
    };
    const before=check();
    chart.dispatchAction({type:'dataZoom',start:25,end:75});
    const zoomed=check();
    assert.notDeepEqual(before.project(...data[30].value),zoomed.project(...data[30].value));
    chart.resize({width:900,height:500});
    const resized=check();
    assert.notDeepEqual(zoomed.project(...data[30].value),resized.project(...data[30].value));
    chart.setOption({animation:false,xAxis:{type:'log'},yAxis:{type:'value'},series:[{type:'scatter',data:[[1,1],[10,2],[100,3]]}]},{notMerge:true});
    assert.equal(scatterAccess(chart,0).project,undefined);
  }finally{chart.dispose();}
});

test('unavailable, nonlinear and unvalidated transforms use the public coordinate fallback', () => {
  const coord={type:'cartesian2d',_transform:[2,0,0,-3,10,90],getArea:()=>({x:10,y:0,width:20,height:90}),getAxis:()=>({scale:{type:'interval',getExtent:()=>[0,10]}})};
  const chart={getModel:()=>({getSeriesByIndex:()=>({coordinateSystem:coord})}),convertToPixel:(_finder,[x,y])=>[2*x+10,-3*y+90]};
  assert.equal(typeof scatterAccess(chart,0).project,'function');
  for (const type of ['log','ordinal']) {
    coord.getAxis=()=>({scale:{type,getExtent:()=>[1,10]}});
    assert.equal(scatterAccess(chart,0).project,undefined);
  }
  coord.getAxis=()=>({scale:{type:'interval',getExtent:()=>[0,10]}});
  chart.convertToPixel=(_finder,[x,y])=>[x*x,y];
  assert.equal(scatterAccess(chart,0).project,undefined);
  delete coord._transform;
  assert.equal(scatterAccess(chart,0).project,undefined);
  assert.equal(scatterAccess({},0).project,undefined);
});

test('circle-only GPU capability preserves noncolor path and cluster symbols through Canvas fallback',()=>{const data=Array.from({length:1000},()=>[0,0]),option={series:[{type:'scatter',data}]};assert.equal(gpuScatterEligible(option),true);for(const symbol of ['rect','triangle','path://M-4,-1L4,-1L4,1Z']){assert.equal(gpuScatterEligible({series:[{type:'scatter',symbol,data}]}),false);assert.equal(gpuScatterEligible({series:[{type:'scatter',symbol,data:[[0,0]]}]},false,1),false);}assert.equal(gpuScatterEligible({series:[{type:'scatter',data:[{value:[0,0],symbol:'diamond'}]}]},false,1),false);assert.equal(gpuScatterEligible({series:[{type:'scatter',symbol:'circle',data}]},false,1),true);});
test('forced WebGL on initialized hardware still honors circle-only capability without hiding Canvas glyphs',()=>{const canvas={style:{},setAttribute(){},addEventListener(){},removeEventListener(){},remove(){},getContext(){throw Error('Already initialized hardware needs no new context');}};globalThis.document={createElement(){return canvas;}};const chart={on(){},off(){},getOption(){return {};}};const host={dataset:{},appendChild(){}};const gpu=new GpuScatter(chart,host);gpu.gl={deleteBuffer(){},deleteProgram(){},getExtension(){return null;}};gpu.program={};gpu.software=false;try{const unsupported={series:[{type:'scatter',symbol:'path://M0,0L1,1L1,0Z',data:[[0,0]],itemStyle:{opacity:.8}}]};assert.equal(gpu.apply(unsupported,false,'webgl'),unsupported);assert.equal(host.dataset.renderer,'canvas');assert.equal(canvas.style.display,'none');const circles={series:[{type:'scatter',symbol:'circle',data:[[0,0]],itemStyle:{opacity:.8}}]};assert.equal(gpu.apply(circles,false,'webgl').series[0].itemStyle.opacity,0);assert.equal(host.dataset.renderer,'webgl');}finally{gpu.dispose();delete globalThis.document;}});

test('legend visibility reads model state without cloning the full point option',()=>{
 let fallback=0;
 const selected={north:false,south:true};
 const chart={getModel:()=>({eachComponent(type,visit){assert.equal(type,'legend');visit({get:key=>{assert.equal(key,'selected');return selected;}});}}),getOption(){fallback++;return {legend:[{selected}]};}};
 assert.deepEqual(legendSelections(chart),[{selected}]);assert.equal(fallback,0);
 assert.deepEqual(legendSelections({getOption:chart.getOption}),[{selected}]);assert.equal(fallback,1);
});

const fastOption = (count = FAST_CANVAS_THRESHOLD) => ({ ...option(count), xAxis: { type: 'value' }, yAxis: { type: 'value' } });

test('fast Canvas batches uniform circle series and retains points and passive overlays by reference', () => {
  const original = fastOption();
  const data = original.series[0].data;
  const large = { ...original.series[0], progressiveChunkMode: 'mod' };
  const small = fastOption(10).series[0];
  const line = { type: 'line', silent: true, showSymbol: false, z: 1, data: [[0, 0], [1, 1]] };
  const rendered = fastCanvasOption({ ...original, series: [large, small, line] });
  assert.equal(rendered.series[0].data, data);
  assert.equal(rendered.series[0].data.at(-1), data.at(-1));
  assert.equal(rendered.series[0].large, true);
  assert.equal(rendered.series[0].progressiveChunkMode, 'sequential');
  assert.ok(rendered.series[0].progressive < data.length);
  assert.equal(large.large, undefined);
  assert.equal(rendered.series[1], small);
  assert.equal(rendered.series[2], line);
});

test('fast Canvas preserves unsupported geometry, styles and nonfinite data in exact Canvas', () => {
  const original = fastOption();
  const series = original.series[0];
  const fallback = [
    fastOption(FAST_CANVAS_THRESHOLD - 1),
    { ...original, xAxis: { type: 'log' } },
    { ...original, xAxis: { type: 'value', min: 1 } },
    { ...original, visualMap: {} },
    { ...original, dataZoom: { filterMode: 'empty' } },
    ...[{ symbol: 'triangle' }, { symbolSize: () => 8 }, { symbolSize: 2 }, { itemStyle: { decal: {} } }, { label: { show: true } }, { encode: { x: 2 } }, { colorBy: 'data' }]
      .map(style => ({ ...original, series: [{ ...series, ...style }] })),
    { ...original, series: [...original.series, { type: 'line', data: [[0, 0]] }] },
    ...[{ value: [null, 0] }, { value: [0, 0], itemStyle: { color: '#ff0000' } }]
      .map(point => ({ ...original, series: [{ ...series, data: [...series.data.slice(1), point] }] })),
  ];
  for (const item of fallback) assert.equal(fastCanvasOption(item), item);
});

test('fast Canvas resumes across repeated exact transitions and leaves zoom, legend and originals intact', () => {
  const savedDocument = globalThis.document;
  const canvas = { style: {}, setAttribute() {}, addEventListener() {}, removeEventListener() {}, remove() {}, getContext() { throw Error('Fast Canvas requires no WebGL'); } };
  globalThis.document = { createElement: () => canvas };
  const original = fastOption();
  const zoom = [{ type: 'inside', start: 25, end: 75 }];
  const legend = [{ selected: { group: false } }];
  let current = {};
  const chart = { on() {}, off() {}, getOption: () => current };
  const host = { dataset: {}, appendChild() {} };
  const gpu = new GpuScatter(chart, host);
  try {
    current = gpu.apply(original, false, 'fast-canvas');
    for (let i = 0; i < 2; i++) {
      assert.equal(host.dataset.renderer, 'fast-canvas');
      assert.equal(current.series[0].large, true);
      current = { ...current, xAxis: [original.xAxis], yAxis: [original.yAxis], dataZoom: zoom, legend, visualMap: [], progressive: 400, progressiveThreshold: 3000 };
      assert.equal(gpu.updateRenderer(false, 'fast-canvas'), null);
      assert.equal(originalChartOption(chart).series, original.series);
      const fallback = gpu.updateRenderer(true, 'fast-canvas');
      assert.deepEqual(fallback.series[0], { ...original.series[0], progressive: 5_000 });
      assert.equal(fallback.series[0].data, original.series[0].data);
      assert.equal(fallback.progressive, undefined);
      assert.equal(gpu.usesProgressiveInteraction, true);
      assert.equal(gpu.updateRenderer(true, 'fast-canvas'), null);
      assert.equal(fallback.dataZoom, zoom);
      assert.equal(fallback.legend, legend);
      assert.equal(host.dataset.renderer, 'canvas');
      current = fallback;
      current = gpu.updateRenderer(false, 'fast-canvas');
      assert.equal(gpu.usesProgressiveInteraction, false);
    }
    assert.equal(gpu.updateRenderer(false, 'canvas').series, original.series);
    assert.equal(host.dataset.renderer, 'canvas');
  } finally {
    gpu.dispose();
    globalThis.document = savedDocument;
  }
});

test('exact Canvas tunes large bubbles during interaction and respects explicit progressive settings', () => {
  const savedDocument = globalThis.document;
  globalThis.document = { createElement: () => ({ style: {}, setAttribute() {}, addEventListener() {}, removeEventListener() {}, remove() {} }) };
  const size = values => Math.sqrt(values[2]);
  const bubble = { ...fastOption().series[0], symbolSize: size };
  const small = fastOption(10).series[0];
  const overlay = { type: 'line', silent: true, showSymbol: false, z: 1, data: [[0, 0], [1, 1]] };
  const original = { ...fastOption(0), series: [bubble, small, overlay] };
  let current = original, optionReads = 0;
  const chart = { on() {}, off() {}, getOption() { optionReads++; return current; } };
  const gpu = new GpuScatter(chart, { dataset: {}, appendChild() {} });
  try {
    assert.equal(gpu.apply(original, false, 'fast-canvas'), original);
    current = gpu.updateRenderer(true, 'fast-canvas');
    assert.equal(gpu.usesProgressiveInteraction, true);
    assert.equal(current.series[0].symbolSize, size);
    assert.equal(current.series[0].data, bubble.data);
    assert.equal(current.series[1], small);
    assert.equal(current.series[2], overlay);
    assert.equal(gpu.updateRenderer(true, 'fast-canvas'), null);
    assert.equal(optionReads, 1);
    assert.equal(originalChartOption(chart).series, original.series);
    assert.equal(gpu.updateRenderer(true, 'canvas').series, original.series);
    assert.equal(gpu.usesProgressiveInteraction, false);

    for (const overrides of [{ progressive: 0 }, { progressive: 300 }, { progressiveThreshold: 20_000 }, { progressiveChunkMode: 'mod' }]) {
      const globalOverride = { ...original, ...overrides };
      const seriesOverride = { ...original, series: [{ ...bubble, ...overrides }] };
      for (const source of [globalOverride, seriesOverride]) {
        assert.equal(gpu.apply(source, true, 'fast-canvas'), source);
        assert.equal(gpu.usesProgressiveInteraction, false);
      }
    }
    assert.equal(gpu.apply({ ...original, series: [small] }, true, 'fast-canvas').series[0], small);
    assert.equal(gpu.usesProgressiveInteraction, false);
  } finally {
    gpu.dispose();
    globalThis.document = savedDocument;
  }
});

test('native large hit indices resolve direct clicks after progressive chunks and filtering', async () => {
  const echarts = await import('echarts');
  const chart = echarts.init(null, undefined, { renderer: 'svg', ssr: true, width: 600, height: 400 });
  const savedDocument = globalThis.document;
  globalThis.document = { createElement: () => ({ style: {}, setAttribute() {}, addEventListener() {}, removeEventListener() {}, remove() {} }) };
  const gpu = new GpuScatter(chart, { dataset: {}, appendChild() {} });
  globalThis.document = savedDocument;
  const original = fastOption(20_001);
  const data = original.series[0].data;
  data.forEach(datum => { datum.value[1] = 0; });
  const probes = [5_002, 10_003, 15_004];
  probes.forEach(i => { data[i].value[1] = 100; });
  original.animation = false;
  original.yAxis.max = 120;
  original.dataZoom = [{ type: 'inside', xAxisIndex: 0 }];
  const zr = chart.getZr();
  const hits = [];
  zr.on('click', gpu.prepareClick);
  chart.on('click', event => hits.push([event.dataIndex, event.data.linkedSelection.conditions[0].values[0]]));
  const clickProbes = () => {
    for (let i = 0; chart._scheduler.unfinished && i < 20; i++) chart._onframe();
    assert.ok(!chart._scheduler.unfinished);
    zr.storage.getDisplayList(true);
    for (const rawIndex of probes) {
      const [x, y] = chart.convertToPixel({ seriesIndex: 0 }, data[rawIndex].value);
      const hovered = zr.handler.findHover(x, y);
      assert.ok(hovered.target, `index ${rawIndex} at ${x}, ${y}`);
      zr.handler.dispatchToElement(hovered, 'click', { zrX: x, zrY: y });
    }
    assert.deepEqual(hits.splice(0), probes.map(i => [i, i]));
  };
  try {
    chart.setOption(gpu.apply(original, false, 'fast-canvas'));
    clickProbes();
    chart.dispatchAction({ type: 'dataZoom', start: 15, end: 85 });
    clickProbes();
  } finally {
    gpu.dispose();
    chart.dispose();
  }
});
