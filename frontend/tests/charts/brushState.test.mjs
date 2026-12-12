import assert from 'node:assert/strict';
import test from 'node:test';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
import * as echarts from 'echarts';
const source=await readFile(new URL('../../src/features/charts/brushState.ts',import.meta.url),'utf8');
const code=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext}}).outputText;
const {brushCursorNeedsUpdate,brushAreasNeedUpdate}=await import('data:text/javascript;base64,'+Buffer.from(code).toString('base64'));

test('idle scatter skips brush resets, while existing cursor and area can be cleared independently',()=>{
 const chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:500,height:300});
 try {
  chart.setOption({animation:false,xAxis:{},yAxis:{},brush:{xAxisIndex:0},series:[{type:'scatter',data:[[1,2],[3,4]]}]});
  assert.equal(brushAreasNeedUpdate(chart),false);
  assert.equal(brushCursorNeedsUpdate(chart,false),false);
  chart.dispatchAction({type:'takeGlobalCursor',key:'brush',brushOption:{brushType:'rect',brushMode:'single'}});
  chart.dispatchAction({type:'brush',areas:[{brushType:'rect',xAxisIndex:0,yAxisIndex:0,coordRange:[[1,2],[2,3]]}]});
  assert.equal(brushCursorNeedsUpdate(chart,false),true);
  assert.equal(brushAreasNeedUpdate(chart),true);
  assert.equal(brushCursorNeedsUpdate(chart,'rect'),false);
  assert.equal(brushCursorNeedsUpdate(chart,'lineX'),true);
  assert.equal(brushAreasNeedUpdate(chart,[[1,2],[2,3]]),false);
  assert.equal(brushAreasNeedUpdate(chart,[[1,2],[2,4]]),true);
  chart.dispatchAction({type:'takeGlobalCursor',key:'brush',brushOption:{brushType:false}});
  assert.equal(brushCursorNeedsUpdate(chart,false),false);
  assert.equal(brushAreasNeedUpdate(chart),true);
  chart.dispatchAction({type:'brush',areas:[]});
  assert.equal(brushAreasNeedUpdate(chart),false);
  assert.equal(brushAreasNeedUpdate({}),true);
 }finally{chart.dispose();}
});
