import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from 'typescript';
import * as echarts from 'echarts';

async function moduleUrl(path,rewrite=js=>js) {
 const source=await readFile(new URL(path,import.meta.url),'utf8');
 const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
 return 'data:text/javascript;base64,'+Buffer.from(rewrite(js)).toString('base64');
}
const limits=await moduleUrl('../../src/features/analytics/analysisAxisLimits.ts');
const presentation=await moduleUrl('../../src/features/charts/chartPresentation.ts',js=>js.replace('../analytics/analysisAxisLimits',limits));
const {applyChartPresentation,presentationControls,measurementAxes}=await import(presentation);
const categories=['Long product family','Another product family'];
const cartesian={grid:{bottom:32},legend:{bottom:0},xAxis:{type:'category',data:categories},yAxis:{type:'value',splitLine:{lineStyle:{color:'red'}}},series:[{type:'bar',name:'Storefront',data:[8,16]}]};

test('category rotation preserves the source options and series, including SVG exports',()=>{
 const pixelChart=echarts.init(null,null,{renderer:'svg',ssr:true,width:460,height:280});
 try{
  pixelChart.setOption(cartesian);assert.match(pixelChart.renderToSVGString(),/Storefront/);
  const styled=applyChartPresentation(cartesian,{category_label_angle:45,hide_gridlines:true,hide_legend:true});
  assert.deepEqual(presentationControls(styled),{grid:true,legend:true,category:true});
  assert.equal(styled.series,cartesian.series);
  assert.deepEqual(cartesian.yAxis.splitLine,{lineStyle:{color:'red'}});
  assert.equal(styled.yAxis.splitLine.show,false);assert.equal(styled.xAxis.axisLabel.rotate,45);assert.equal(styled.grid.containLabel,true);
  pixelChart.setOption(styled,{notMerge:true});const exported=pixelChart.renderToSVGString();
  assert.doesNotMatch(exported,/Storefront/);assert.match(exported,/matrix\(0\.707/);assert.match(exported,/Long product/);
 }finally{pixelChart.dispose();}
});

test('unavailable controls preserve custom layouts and numeric/time axis semantics',()=>{
 const calendar={calendar:{},visualMap:{type:'continuous'}};
 assert.deepEqual(presentationControls(calendar),{grid:false,category:false,legend:false});
 assert.deepEqual(applyChartPresentation(calendar,{category_label_angle:90,hide_legend:true,hide_gridlines:true}),calendar);
 for(const type of ['value','time']){
  const source={...cartesian,xAxis:{type,axisLabel:{formatter:'{value}'}}};
  const styled=applyChartPresentation(source,{category_label_angle:90});
  assert.equal(styled.xAxis,source.xAxis);assert.equal(styled.grid,source.grid);
 }
});

test('native numeric bounds use original units, independent axes and a valid automatic counterpart',()=>{
 const source={...cartesian,xAxis:{type:'value',prismDataScale:1e200},yAxis:{type:'value'}};
 assert.deepEqual(measurementAxes('scatter',source),{x:'value',y:'value'});
 const result=applyChartPresentation(source,{axis_limits:{x:{min:2e200,max:4e200},y:{max:-8}}},'scatter');
 assert.equal(result.xAxis.min,2);assert.equal(result.xAxis.max,4);assert.equal(result.yAxis.max,-8);
 assert.ok(result.yAxis.min({min:10,max:20}) < -8);assert.equal(result.series,source.series);
 assert.equal(source.xAxis.min,undefined);
 const bar=applyChartPresentation(cartesian,{axis_limits:{x:{min:5},y:{max:24}}},'bar');
 assert.equal(bar.xAxis,cartesian.xAxis);assert.equal(bar.yAxis.min({min:8,max:16}),0);
 assert.equal(applyChartPresentation(cartesian,{axis_limits:{y:{max:24}}},'percent_stacked').yAxis,cartesian.yAxis);
 assert.deepEqual(measurementAxes('line',{...cartesian,xAxis:{type:'time'}}),{y:'value'});
 assert.deepEqual(measurementAxes('combo',{...cartesian,yAxis:[{type:'value'},{type:'value'}]}),{});
 const graph=echarts.init(null,null,{renderer:'svg',ssr:true,width:400,height:300});
 try {
  graph.setOption(bar);assert.match(graph.renderToSVGString(),/>24<\/text>/);
  graph.setOption(applyChartPresentation(cartesian,{},'bar'),{notMerge:true});assert.doesNotMatch(graph.renderToSVGString(),/>24<\/text>/);
 }finally{graph.dispose();}
});

test('reference line extends an automatic scale in original units and survives legend interaction and SVG export',()=>{
 const measured={...cartesian,yAxis:{type:'value',prismDataScale:1e200,min:0,max:16}};
 const configured=applyChartPresentation(measured,{reference_line:{axis:'y',value:2e201,label:'Sales target'}},'bar');
 assert.equal(configured.series[0],measured.series[0]);assert.equal(measured.series.length,1);
 assert.equal(configured.series[1].silent,true);assert.equal(configured.series[1].data.length,0);
 assert.equal(configured.series[1].markLine.data[0].yAxis,20);assert.equal(configured.yAxis.max,20);
 const graph=echarts.init(null,null,{renderer:'svg',ssr:true,width:520,height:330});
 try{
  graph.setOption(configured);
  assert.match(graph.renderToSVGString(),/Sales target · 2e\+201/);
  graph.dispatchAction({type:'legendUnSelect',name:'Storefront'});
  assert.match(graph.renderToSVGString(),/Sales target · 2e\+201/);
 }finally{graph.dispose();}
});

test('reference lines follow numeric physical axes, honor manual bounds, and preserve native query data',()=>{
 const withLine=(option,kind,axis,value,limits)=>applyChartPresentation(option,{reference_line:{axis,value},axis_limits:limits},kind);
 const horizontal={...cartesian,xAxis:cartesian.yAxis,yAxis:cartesian.xAxis};
 assert.equal(withLine(horizontal,'horizontal','x',-2).series[1].markLine.data[0].xAxis,-2);
 assert.equal(withLine(horizontal,'horizontal','y',-2).series,horizontal.series);
 assert.equal(withLine(cartesian,'bar','y',22,{y:{max:20}}).series,cartesian.series);
 assert.equal(withLine(cartesian,'bar','y',20,{y:{max:20}}).series[1].markLine.label.formatter(),'20');
 assert.equal(withLine(cartesian,'bar','y',0).series[1].markLine.label.formatter(),'0');
 assert.equal(withLine({...cartesian,yAxis:{type:'value',prismDataScale:1e-300}},'line','y',1e300).series,cartesian.series);
 assert.equal(withLine({...cartesian,yAxis:{type:'value',prismDataScale:1e300}},'line','y',1e-300).series,cartesian.series);
 assert.equal(withLine(cartesian,'percent_stacked','y',90).series,cartesian.series);
 const graph=echarts.init(null,null,{renderer:'svg',ssr:true,width:520,height:330});
 try{
  graph.setOption(withLine(cartesian,'bar','y',27));
  assert.ok(graph.getModel().getComponent('yAxis').axis.scale.getExtent()[1]>=27);
 }finally{graph.dispose();}
});
