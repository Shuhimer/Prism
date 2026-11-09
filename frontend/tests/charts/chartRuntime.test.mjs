import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from 'typescript';
import * as echarts from 'echarts/core';
import * as charts from 'echarts/charts';
import * as components from 'echarts/components';
import * as renderers from 'echarts/renderers';

// Use the production registration list. Importing all of echarts masks missing components.
const runtime=await readFile(new URL('../../src/features/charts/ChartView.tsx',import.meta.url),'utf8');
const registrations=runtime.match(/echarts\.use\(\[([^\]]+)\]\)/)[1].split(',').map(name=>name.trim());
echarts.use(registrations.map(name=>charts[name]||components[name]||renderers[name]));
const compile=source=>ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const url=source=>'data:text/javascript;base64,'+Buffer.from(source).toString('base64');
const missingnessOptionsURL=url(compile(await readFile(new URL('../../src/features/charts/missingnessOptions.ts',import.meta.url),'utf8')));
const diagnosticOptionsURL=url(compile(await readFile(new URL('../../src/features/charts/diagnosticOptions.ts',import.meta.url),'utf8')));
const networkURL=url(compile(await readFile(new URL('../../src/features/charts/networkOptions.ts',import.meta.url),'utf8')));
const scale=url(compile(await readFile(new URL('../../src/features/charts/coordinateScale.ts',import.meta.url),'utf8')));
const extended=url(compile(await readFile(new URL('../../src/features/charts/extendedOptions.ts',import.meta.url),'utf8')));
const {chartOption}=await import(url(compile((await readFile(new URL('../../src/features/charts/chartOptions.ts',import.meta.url),'utf8')).replace("'./missingnessOptions'",JSON.stringify(missingnessOptionsURL)).replace("'./diagnosticOptions'",JSON.stringify(diagnosticOptionsURL)).replace("'./networkOptions'",JSON.stringify(networkURL)).replace("'./coordinateScale'",JSON.stringify(scale)).replace("'./extendedOptions'",JSON.stringify(extended)))));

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
