import assert from 'node:assert/strict';
import test from 'node:test';
import {readFile} from 'node:fs/promises';
import ts from 'typescript';
import * as echarts from 'echarts';
const source=await readFile(new URL('../../src/features/charts/brushState.ts',import.meta.url),'utf8');
const code=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext}}).outputText;
const {brushNeedsReset}=await import('data:text/javascript;base64,'+Buffer.from(code).toString('base64'));

test('idle scatter skips brush resets, while existing cursor and area can be cleared independently',()=>{
 const chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:500,height:300});
 try {
  chart.setOption({animation:false,xAxis:{},yAxis:{},brush:{xAxisIndex:0},series:[{type:'scatter',data:[[1,2],[3,4]]}]});
  assert.equal(brushNeedsReset(chart,'areas'),false);
  assert.equal(brushNeedsReset(chart,'cursor'),false);
  chart.dispatchAction({type:'takeGlobalCursor',key:'brush',brushOption:{brushType:'rect',brushMode:'single'}});
  chart.dispatchAction({type:'brush',areas:[{brushType:'rect',xAxisIndex:0,yAxisIndex:0,coordRange:[[1,2],[2,3]]}]});
  assert.equal(brushNeedsReset(chart,'cursor'),true);
  assert.equal(brushNeedsReset(chart,'areas'),true);
  chart.dispatchAction({type:'takeGlobalCursor',key:'brush',brushOption:{brushType:false}});
  assert.equal(brushNeedsReset(chart,'cursor'),false);
  assert.equal(brushNeedsReset(chart,'areas'),true);
  chart.dispatchAction({type:'brush',areas:[]});
  assert.equal(brushNeedsReset(chart,'areas'),false);
  assert.equal(brushNeedsReset({},'areas'),true);
 }finally{chart.dispose();}
});
