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
const {applyChartPresentation,presentationControls,measurementAxes,updateChartPresentation}=await import(presentation);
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

test('scatter lines connect the mean at each sorted displayed X, per legend group',()=>{
 const start=Date.UTC(2026,0,1),next=start+864e5,end=next+864e5;
 const selection={conditions:[{column:'x',operator:'range',lower:end,upper:end}]};
 const source={
  ...cartesian,color:['#1461ce','#228045','#9e221e'],tooltip:{trigger:'item'},brush:{xAxisIndex:0,yAxisIndex:0},
  xAxis:{type:'time'},yAxis:{type:'value',prismDataScale:1e200},
  series:[
   {type:'scatter',name:'East',data:[{value:[end,4],linkedSelection:selection},{value:[start,1]},{value:[start,3]},{value:[next,7]},{value:[next,null]}]},
   {type:'scatter',name:'West',data:[[end,8],[start,4],[end,12]]},
   {type:'scatter',name:'One date',data:[[start,19],[start,21]]},
  ],
 };
 const settings={scatter_line:'x_mean'};
 const option=applyChartPresentation(source,settings,'scatter','Mean Y by X (sampled points)');
 assert.deepEqual(option.series.slice(0,3),source.series);
 assert.equal(option.series[0],source.series[0]);
 assert.equal(option.series[0].data[0].linkedSelection,selection);
 assert.equal(option.brush,source.brush);
 assert.deepEqual(option.series.slice(3).map(s=>[s.name,s.data]),[['East',[[start,2],[next,7],[end,4]]],['West',[[start,4],[end,10]]]]);
 assert.ok(option.series.slice(3).every(series=>series.silent&&!series.showSymbol&&!series.tooltip.show));
 assert.equal(applyChartPresentation(source,settings,'bubble').series,source.series);
 assert.equal(applyChartPresentation(source,{},'scatter').series,source.series);
 assert.equal(applyChartPresentation({...source,yAxis:{...source.yAxis,show:false}},settings,'scatter').series,source.series);
 const graph=echarts.init(null,null,{renderer:'svg',ssr:true,width:520,height:330});
 try{
  graph.setOption(source);
  const extent=graph.getModel().getComponent('yAxis').axis.scale.getExtent();
  graph.setOption(option,{notMerge:true});
  const svg=graph.renderToSVGString();
  assert.match(svg,/Mean Y by X \(sampled points\)/);
  assert.match(svg,/<path[^>]+stroke="#1461ce"[^>]+stroke-dasharray=/);
  assert.match(svg,/<path[^>]+stroke="#228045"[^>]+stroke-dasharray=/);
  assert.deepEqual(graph.getModel().getComponent('yAxis').axis.scale.getExtent(),extent);
  graph.dispatchAction({type:'legendUnSelect',name:'East'});
  assert.deepEqual(graph.getModel().getSeries().filter(series=>!graph.getModel().isSeriesFiltered(series)).map(series=>series.name),['West','One date','West']);
  assert.doesNotMatch(graph.renderToSVGString(),/<path[^>]+stroke="#1461ce"[^>]+stroke-dasharray=/);
 }finally{graph.dispose();}
});

test('scatter means retain small contributions and display edits preserve other settings',()=>{
 const chart={...cartesian,xAxis:{type:'value'},series:{type:'scatter',data:[[1,1e150],[1,1],[1,-1e150],[2,8]]}};
 assert.deepEqual(applyChartPresentation(chart,{scatter_line:'x_mean'},'scatter').series[1].data,[[1,1/3],[2,8]]);
 assert.equal(updateChartPresentation({presentation:{scatter_line:'x_mean'}},{scatter_line:undefined}).presentation,undefined);
 assert.deepEqual(updateChartPresentation({presentation:{combo_points:true,category_label_angle:0}},{hide_legend:undefined}).presentation,{combo_points:true,category_label_angle:0,hide_legend:undefined});
});

test('bar values use original measurements and suppress missing bars',()=>{
 const source={...cartesian,series:[{type:'bar',data:[{value:2,valueEvidence:{value:2e200}},{value:0,valueEvidence:{}},{value:-0.00123456789,valueEvidence:{value:-0.00123456789}}]}]};
 for(const kind of ['bar','horizontal','stacked']){
  const styled=applyChartPresentation(source,{show_bar_values:true},kind);
  const label=styled.series[0].label;
  assert.equal(label.show,true);
  assert.equal(label.formatter({data:source.series[0].data[0]}),'2.0000e+200');
  assert.equal(label.formatter({data:source.series[0].data[1]}),'');
  assert.equal(label.formatter({data:source.series[0].data[2]}),'-0.00123457');
  assert.equal(styled.series[0].labelLayout.hideOverlap,true);
 }
 for(const kind of ['bar','horizontal','stacked','grouped','percent_stacked']){
  const {formatter}=applyChartPresentation(source,{show_bar_values:true},kind).series[0].label;
  assert.equal(formatter({data:{value:[1,.25],sourceRow:{value:25}}}),kind==='percent_stacked'?'25%':'25');
  assert.equal(formatter({data:{value:[1,null]}}),'');
 }
 assert.equal(applyChartPresentation(source,{},'bar').series,source.series);
 assert.equal(applyChartPresentation(source,{show_bar_values:true},'histogram').series,source.series);
});

test('stacked percentage labels survive SVG export in the plotted units',()=>{
 const chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:500,height:280});
 try{
  const option={...cartesian,series:[{type:'bar',data:[{value:37.5,sourceRow:{value:37.5,raw_value:1500}}]}]};
  chart.setOption(applyChartPresentation(option,{show_bar_values:true},'percent_stacked'));
  assert.match(chart.renderToSVGString(),/>37\.5%<\/text>/);
 }finally{chart.dispose();}
});

test('outside bar values render beyond positive and negative ends on both orientations',()=>{
 const graph=echarts.init(null,null,{renderer:'svg',ssr:true,width:600,height:400});
 try{
  for(const kind of ['bar','horizontal','grouped']){
   const horizontal=kind==='horizontal';
   const category={type:'category',data:['Positive','Negative']},measure={type:'value'};
   const source={animation:false,grid:{left:100,right:100,top:50,bottom:50},
    xAxis:horizontal?measure:category,yAxis:horizontal?category:measure,
    series:[{type:'bar',data:[3,-2].map(value=>({value,valueEvidence:{value}}))}]};
   const result=applyChartPresentation(source,{show_bar_values:true,bar_value_position:'outside'},kind);
   assert.equal(result.series[0].label.position,'outside');
   assert.equal(source.series[0].label,undefined);
   graph.setOption(result,{notMerge:true});
   assert.match(graph.renderToSVGString(),/>3<\/text>/);
   assert.match(graph.renderToSVGString(),/>-2<\/text>/);
   const data=graph.getModel().getSeries()[0].getData();
   for(let i=0;i<2;i++){
    const bar=data.getItemGraphicEl(i),label=bar.getTextContent();
    const rect=label.getBoundingRect().clone();rect.applyTransform(label.getComputedTransform());
    const shape=bar.shape;
    if(horizontal){
     if(i===0)assert.ok(rect.x>shape.x+shape.width);
     else assert.ok(rect.x+rect.width<shape.x+shape.width);
    }else{
     if(i===0)assert.ok(rect.y+rect.height<shape.y+shape.height);
     else assert.ok(rect.y>shape.y+shape.height);
    }
   }
  }
 }finally{graph.dispose();}
});

test('saved outside placement keeps stacked segments inside and works after values are toggled',()=>{
 for(const kind of ['stacked','percent_stacked']){
  assert.equal(applyChartPresentation(cartesian,{show_bar_values:true,bar_value_position:'outside'},kind).series[0].label.position,'inside');
 }
 const config={presentation:{show_bar_values:true,bar_value_position:'outside'}};
 const hidden=updateChartPresentation(config,{show_bar_values:undefined});
 assert.equal(hidden.presentation.bar_value_position,'outside');
 assert.equal(applyChartPresentation(cartesian,hidden.presentation,'bar').series,cartesian.series);
 const restored=updateChartPresentation(hidden,{show_bar_values:true});
 assert.equal(applyChartPresentation(cartesian,restored.presentation,'bar').series[0].label.position,'outside');
});
