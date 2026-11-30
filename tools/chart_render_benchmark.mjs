/** Build an isolated browser benchmark from the same production GPU implementation. */
import { mkdir, writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { spawnSync } from 'node:child_process';
import { build } from '../frontend/node_modules/esbuild/lib/main.js';
const root = resolve(import.meta.dirname, '..');
const directory = resolve(root, '.tools/chart-benchmark');
await mkdir(directory, { recursive: true });
const source = `
import * as echarts from '${root}/frontend/node_modules/echarts/core';
import { ScatterChart } from '${root}/frontend/node_modules/echarts/charts';
import { GridComponent, TooltipComponent, LegendComponent } from '${root}/frontend/node_modules/echarts/components';
import { CanvasRenderer } from '${root}/frontend/node_modules/echarts/renderers';
import { GpuScatter } from '${root}/frontend/src/features/charts/GpuScatter';
echarts.use([ScatterChart,GridComponent,TooltipComponent,LegendComponent,CanvasRenderer]);
window.runTrial=(mode,count)=>new Promise((resolve,reject)=>{
 const host=document.createElement('div');Object.assign(host.style,{width:'900px',height:'500px',position:'relative'});document.body.appendChild(host);
 const started=performance.now();const chart=echarts.init(host,undefined,{renderer:'canvas'});const gpu=new GpuScatter(chart,host);
 const option={animation:false,color:['#6c5ce7'],backgroundColor:'#ffffff',grid:{left:60,right:30,top:30,bottom:50},xAxis:{type:'value'},yAxis:{type:'value'},series:[{type:'scatter',symbolSize:8,itemStyle:{opacity:.72},data:Array.from({length:count},(_,i)=>[i,(i*73)%1009])}]};
 const timer=setTimeout(()=>{gpu.dispose();chart.dispose();host.remove();reject(Error('render timeout'));},count>=100000?180000:15000);
 chart.on('finished',()=>{const milliseconds=performance.now()-started;clearTimeout(timer);requestAnimationFrame(()=>{
   const canvas=host.querySelector('canvas[aria-hidden=true]');const gl=host.dataset.renderer==='webgl'?canvas?.getContext('webgl'):null;const ext=gl?.getExtension('WEBGL_debug_renderer_info');
   const result={milliseconds,renderer:host.dataset.renderer,driver:gl ? gl.getParameter(ext?.UNMASKED_RENDERER_WEBGL||gl.RENDERER):null};
   gpu.dispose();chart.dispose();host.remove();resolve(result);
 });});
 chart.setOption(gpu.apply(option,false,mode),{notMerge:true});
});
`;
await writeFile(resolve(directory, 'entry.ts'), source);
await build({ entryPoints:[resolve(directory,'entry.ts')],bundle:true,format:'iife',platform:'browser',outfile:resolve(directory,'bundle.js'),logLevel:'warning' });
await writeFile(resolve(directory,'index.html'), '<!doctype html><meta charset="utf-8"><style>:root{--text-muted:#505a70}body{margin:0}</style><script src="bundle.js"></script>');
const result=spawnSync(process.env.PRISM_BENCHMARK_PYTHON || 'python',[resolve(root,'tools/browser/chart_render_runner.py'),directory,...process.argv.slice(2)],{stdio:'inherit'});
process.exitCode=result.status??1;
