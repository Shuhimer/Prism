import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
import * as echarts from 'echarts/core';
import * as charts from 'echarts/charts';
import * as components from 'echarts/components';
import * as features from 'echarts/features';
import * as renderers from 'echarts/renderers';

// Use the production registration list. Importing all of echarts masks missing components.
const runtime=await readFile(new URL('../../src/features/charts/ChartView.tsx',import.meta.url),'utf8');
const registrations=runtime.match(/echarts\.use\(\[([^\]]+)\]\)/)[1].split(',').map(name=>name.trim());
echarts.use(registrations.map(name=>charts[name]||components[name]||features[name]||renderers[name]));
const compile=source=>ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const url=source=>'data:text/javascript;base64,'+Buffer.from(source).toString('base64');
const missingnessOptionsURL=url(compile(await readFile(new URL('../../src/features/charts/missingnessOptions.ts',import.meta.url),'utf8')));
const diagnosticOptionsURL=url(compile(await readFile(new URL('../../src/features/charts/diagnosticOptions.ts',import.meta.url),'utf8')));
const forestOptionsURL='data:text/javascript;base64,'+Buffer.from(ts.transpileModule(await readFile(new URL('../../src/features/charts/forestOptions.ts',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText).toString('base64');
const networkURL=url(compile(await readFile(new URL('../../src/features/charts/networkOptions.ts',import.meta.url),'utf8')));
const scale=url(compile(await readFile(new URL('../../src/features/charts/coordinateScale.ts',import.meta.url),'utf8')));
const extended=url(compile((await readFile(new URL('../../src/features/charts/extendedOptions.ts',import.meta.url),'utf8')).replace("'./coordinateScale'",JSON.stringify(scale))));
const {chartOption}=await import(url(compile((await readFile(new URL('../../src/features/charts/chartOptions.ts',import.meta.url),'utf8')).replace("'./forestOptions'",JSON.stringify(forestOptionsURL)).replace("'./missingnessOptions'",JSON.stringify(missingnessOptionsURL)).replace("'./diagnosticOptions'",JSON.stringify(diagnosticOptionsURL)).replace("'./networkOptions'",JSON.stringify(networkURL)).replace("'./coordinateScale'",JSON.stringify(scale)).replace("'./extendedOptions'",JSON.stringify(extended)))));

test('production tree-shaken renderer actually creates two change boundary markers',()=>{
  const option=chartOption({kind:'line',x:'step',y:'reading'},{change_points:[2.5,4.5],x_axis_type:'value',data:[0,0,4,4,-2,-2].map((value,i)=>({x:i+1,value}))});
  const chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:900,height:500});
  try{
    chart.setOption(option);
    const paths=chart.renderToSVGString().match(/<path[^>]+>/g)||[];
    const boundaries=paths.filter(path=>path.includes('stroke="#6c5ce7"')&&path.includes('stroke-dasharray'));
    assert.equal(boundaries.length,2,'Both boundary lines must actually render with the production component registry');
  }finally{chart.dispose();}
});

test('production component registry paints the unavailable waterfall recovery message instead of an aria-only blank',()=>{
 const option=chartOption({kind:'waterfall',x:'step',y:'change'},{kind:'waterfall',data:[{label:'A',value:1.6e308},{label:'B',value:1.6e308}],aggregation:{}}),chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:400,height:250});
 try{
  chart.setOption(option);const svg=chart.renderToSVGString(),painted=chart.getZr().storage.getDisplayList().filter(item=>item.type==='tspan'&&item.style?.text==='Exceeds numeric range'&&!item.invisible&&!item.ignore);
  assert.equal(painted.length,1,'The actual recovery text must be in the production renderer display list, not just ARIA');assert.match(svg,/<text[^>]*>Exceeds numeric range<\/text>/);const rect=painted[0].getBoundingRect().clone();rect.applyTransform(painted[0].getComputedTransform());assert.ok(rect.width>0&&rect.height>0);assert.ok(rect.x>=0&&rect.y>=0&&rect.x+rect.width<=400&&rect.y+rect.height<=250);
 }finally{chart.dispose();}
});
