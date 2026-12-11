import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
import * as echarts from 'echarts';

const source=await readFile(new URL('../../src/features/charts/chartImageExport.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext}}).outputText;
const {chartImageExportOption}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);

test('synchronous snapshots disable progressive work for every series without mutating live chart options',()=>{
 const formatter=value=>`${value} units`,data=[[0,1],[1,2]];
 const series=[{type:'scatter',data,progressive:400},{type:'heatmap',data,progressive:1000}];
 const option={animation:true,legend:[{selected:{hidden:false}}],dataZoom:[{start:25,end:75}],tooltip:{formatter},series};
 const snapshot=chartImageExportOption(option);
 assert.equal(snapshot.animation,false);
 assert.deepEqual(snapshot.series.map(item=>item.progressive),[0,0]);
 assert.equal(snapshot.series[0].data,data);
 assert.equal(snapshot.legend,option.legend);assert.equal(snapshot.dataZoom,option.dataZoom);
 assert.equal(snapshot.tooltip.formatter,formatter);
 assert.equal(option.animation,true);assert.deepEqual(series.map(item=>item.progressive),[400,1000]);
 assert.equal(chartImageExportOption({series:series[0]}).series.progressive,0);
 assert.equal(chartImageExportOption({}).series,undefined);
});

test('SVG snapshots preserve live legend filtering and zoomed scatter coordinates',()=>{
 const live=echarts.init(null,null,{renderer:'svg',ssr:true,width:600,height:400});
 const snapshot=echarts.init(null,null,{renderer:'svg',ssr:true,width:600,height:400});
 try {
  live.setOption({animation:false,legend:{},xAxis:{min:0,max:100},yAxis:{min:0,max:100},dataZoom:[{type:'inside',xAxisIndex:0}],series:[
   {name:'visible',type:'scatter',symbolSize:12,itemStyle:{color:'#ab1234'},data:[[10,10],[50,50],[90,90]]},
   {name:'hidden',type:'scatter',itemStyle:{color:'#1234ab'},data:[[50,60]]},
  ]});
  live.dispatchAction({type:'legendUnSelect',name:'hidden'});
  live.dispatchAction({type:'dataZoom',start:25,end:75});
  snapshot.setOption(chartImageExportOption(live.getOption()));
  const svg=snapshot.renderToSVGString();
  assert.equal(snapshot.getModel().getSeriesByIndex(0).getData().count(),1);
  assert.deepEqual(snapshot.convertToPixel({seriesIndex:0},[50,50]),live.convertToPixel({seriesIndex:0},[50,50]));
  assert.equal(snapshot.getOption().legend[0].selected.hidden,false);
  assert.equal((svg.match(/fill="#ab1234"/g)||[]).length,2,'one point and one legend icon');
  assert.equal((svg.match(/fill="#1234ab"/g)||[]).length,0,'unselected series is absent');
 } finally { live.dispose();snapshot.dispose(); }
});
