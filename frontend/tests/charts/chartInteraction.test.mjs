import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from 'typescript';
const scaleURL='data:text/javascript;base64,'+Buffer.from(ts.transpileModule(await readFile(new URL('../../src/features/charts/coordinateScale.ts',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText).toString('base64');
const js=ts.transpileModule((await readFile(new URL('../../src/features/charts/chartInteraction.ts',import.meta.url),'utf8')).replace("'./coordinateScale'",JSON.stringify(scaleURL)),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {brushMode,brushSelection}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
const config={kind:'bar',x:'category',y:'sales'};
const data={data:['A','B','C'].map(label=>({label})),selections:['A','B','C'].map(value=>({conditions:[{column:'category',operator:'in',values:[value]}]}))};
test('categorical drag unions exact raw values; aggregate sales never become raw filters',()=>{
 assert.deepEqual(brushSelection(config,data,{coordRange:[0,1]}).conditions,[{column:'category',operator:'in',values:['A','B']}]);
 assert.equal(brushSelection(config,data,{coordRange:[0.1,0.2]}),null);
});
test('horizontal uses category Y; numeric/time lines use source X only',()=>{
 assert.equal(brushMode({...config,kind:'horizontal'},data),'lineY');
 for(const type of ['time','value'])assert.deepEqual(brushSelection({...config,kind:'line'}, {...data,x_axis_type:type},{coordRange:[200,100]}).conditions,[{column:'category',operator:'range',lower:100,upper:200}]);
});
test('grouped selections do not mix series into false AND predicates',()=>{
 const payload={extended:true,data:[{x:'A'},{x:'A'},{x:'B'}],selections:[0,1,2].map(i=>({conditions:[{column:'category',operator:'in',values:[i<2?'A':'B']},{column:'segment',operator:'in',values:[String(i)]}]}))};
 assert.deepEqual(brushSelection({...config,kind:'grouped'},payload,{coordRange:[0,0]}).conditions,[{column:'category',operator:'in',values:['A']}]);
});
test('scatter matrix uses selected subplot dimensions, not builder X/Y',()=>{
 assert.deepEqual(brushSelection({...config,kind:'scatter_matrix'},{dimensions:[{name:'a'},{name:'b'}]},{xAxisIndex:2,coordRange:[[1,2],[3,4]]}).conditions,[{column:'a',operator:'range',lower:1,upper:2},{column:'b',operator:'range',lower:3,upper:4}]);
 assert.equal(brushSelection({...config,kind:'scatter'},data,{coordRange:[[NaN,2],[1,3]]}),null);
});
test('KDE brush selects observations, not density or grouping',()=>{
 assert.equal(brushSelection({...config,kind:'kde'},data,{coordRange:[2,8]}).conditions[0].column,'sales');
});
test('disjoint bucket ranges are not broadened into unselected rows',()=>{
 const payload={...data,selections:[0,1,2].map(i=>({conditions:[{column:'n',operator:'range',lower:i*10,upper:i*10+5}]}))};
 assert.equal(brushSelection({...config,kind:'histogram'},payload,{coordRange:[0,1]}),null);
});
test('unsupported category counts are rejected before the server query',()=>{
 const data={data:Array.from({length:201},(_,i)=>({label:String(i)})),selections:Array.from({length:201},(_,i)=>({conditions:[{column:'category',operator:'in',values:[String(i)]}]}))};
 assert.equal(brushSelection(config,data,{coordRange:[0,200]}),null);
});
test('time chip text retains temporal meaning and matrix panel identity is mandatory',()=>{
 const selection=brushSelection({...config,kind:'line'},{...data,x_axis_type:'time'},{coordRange:[0,86400000]});
 assert.match(selection.label,/1970-01-01/);
 assert.equal(brushSelection({...config,kind:'scatter_matrix'},{dimensions:[{name:'a'},{name:'b'}]},{coordRange:[[1,2],[3,4]]}),null);
 assert.equal(brushSelection({...config,kind:'geo'},data,{coordRange:[[1,2],[3,4]]}).conditions[0].column,'category');
});
test('matrix rectangle retains both categorical axes without inventing cell measures',()=>{
 const payload={extended:true,data:[{x:'A',group:'G1'},{x:'A',group:'G2'},{x:'B',group:'G1'}],selections:[0,1,2].map(i=>({conditions:[{column:'category',operator:'in',values:[i<2?'A':'B']}]}))};
 const result=brushSelection({...config,kind:'matrix_heatmap',group:'segment'},payload,{coordRange:[[0,1],[1,1]]});
 assert.deepEqual(result.conditions,[{column:'category',operator:'in',values:['A','B']},{column:'segment',operator:'in',values:['G2']}]);
});

test('ECDF brush maps horizontal coordinates to measured Y, never empty X or probability',()=>{
 const config={kind:'ecdf',x:'',y:'amount',group:'segment'};
 const data={x_axis_type:'value',data:[],selections:[]};
 assert.equal(brushMode(config,data),'lineX');
 assert.deepEqual(brushSelection(config,data,{coordRange:[9,2]}).conditions,[{column:'amount',operator:'range',lower:2,upper:9}]);
 assert.equal(brushSelection(config,data,{coordRange:[NaN,2]}),null);
});

test('horizontal dumbbell brushing unions category predicates rather than numeric endpoint means',()=>{
 const cfg={kind:'dumbbell',x:'category',y:'before',secondary_y:'after'};
 const result={x_axis_type:'category',data:[{label:'a',x:'a',value:2,secondary:5}],selections:[{conditions:[{column:'category',operator:'in',values:['a']}]}]};
 assert.equal(brushMode(cfg,result),'lineY');
 assert.deepEqual(brushSelection(cfg,result,{coordRange:[-.2,.2]}).conditions,[{column:'category',operator:'in',values:['a']}]);
});

test('ECDF brushes denormalize to finite original measurement predicates',()=>{
 const config={kind:'ecdf',x:'',y:'amount'};
 const huge={data:[{x:-1e308},{x:0},{x:1e308}],selections:[]};
 assert.deepEqual(brushSelection(config,huge,{coordRange:[-.5,.5]}).conditions,[{column:'amount',operator:'range',lower:-5e307,upper:5e307}]);
 const clamped=brushSelection(config,huge,{coordRange:[-10,10]}).conditions[0];assert.equal(clamped.lower,-Number.MAX_VALUE);assert.equal(clamped.upper,Number.MAX_VALUE);assert.doesNotMatch(JSON.stringify(clamped),/null/);
 const tiny=brushSelection(config,{data:[{x:-1e-308},{x:1e-308}]},{coordRange:[-.5,.5]}).conditions[0];assert.equal(tiny.lower,-5e-309);assert.equal(tiny.upper,5e-309);
 assert.equal(brushMode({kind:'bland_altman',x:'a',y:'b'},huge),null);
});

test('projected ECDF brush rejects outside MAX and subnormal gaps without false matches',()=>{
 const config={kind:'ecdf',x:'',y:'amount'};
 const outside=brushSelection(config,{data:[{x:Number.MAX_VALUE}]},{coordRange:[1.85,1.89]}).conditions[0];assert.deepEqual(outside,{column:'amount',operator:'range',lower:0,upper:0,upper_inclusive:false});
 const tiny=brushSelection(config,{data:[{x:5e-324},{x:1e-323}]},{coordRange:[.6,.9]}).conditions[0];assert.equal(tiny.upper_inclusive,false);
 const source={data:[{x:-1e-320},{x:0},{x:1e308}]};
 const empty=brushSelection(config,source,{coordRange:[-1e-300,-1e-301]}).conditions[0];assert.ok(empty.upper< -1e-320);
 const zero=brushSelection(config,source,{coordRange:[0,0]}).conditions[0];assert.ok(zero.lower<=-1e-320&&zero.upper>=0);assert.ok(zero.upper<1e308);
});

test('bump brushing uses typed time only and never converts rank/numeric periods to measure filters',()=>{
 const config={kind:'bump',x:'time',y:'amount'};
 assert.equal(brushMode(config,{data:[],x_axis_type:'value'}),null);assert.equal(brushMode(config,{data:[],x_axis_type:'time'}),'lineX');
 assert.deepEqual(brushSelection(config,{data:[],x_axis_type:'time'},{coordRange:[1000,2000]}).conditions,[{column:'time',operator:'range',lower:1000,upper:2000}]);
});

test('derived ACF lag zero and other bars cannot produce native source predicates',()=>{
 const config={kind:'acf',x:'order',y:'value'};const result={data:[{lag:0,value:1}],x_axis_type:'value',selections:[]};assert.equal(brushMode(config,result),null);assert.equal(brushSelection(config,result,{coordRange:[0,2]}),null);
});

test('Gantt never substitutes overlap brushing with a source-start range',()=>{
 const config={kind:'gantt',x:'start',y:'end',group:'task'};const data={x_axis_type:'time',data:[{x:0,x_end:100}],selections:[{conditions:[{column:'start',operator:'in',values:['native']},{column:'end',operator:'in',values:['native-end']}]}]};assert.equal(brushMode(config,data),null);assert.equal(brushSelection(config,data,{coordRange:[20,30]}),null);
});
test('normal QQ never creates source predicates from theoretical quantiles or engineering coordinates',()=>{const cfg={kind:'qq',x:'',y:'measurement'},result={qq:{derived_brush:false},data:[{x:2,y:1,observed_text:'1e308'}],selections:[{conditions:[{column:'measurement',operator:'in',values:['native'] }]}]};assert.equal(brushMode(cfg,result),null);assert.equal(brushSelection(cfg,result,{coordRange:[0,2]}),null);});
