import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const scaleURL='data:text/javascript;base64,'+Buffer.from(ts.transpileModule(await readFile(new URL('../../src/features/charts/coordinateScale.ts',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText).toString('base64');
const distributionURL='data:text/javascript;base64,'+Buffer.from(ts.transpileModule(await readFile(new URL('../../src/features/charts/distributionPresentation.ts',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText).toString('base64');
const js=ts.transpileModule((await readFile(new URL('../../src/features/charts/chartInteraction.ts',import.meta.url),'utf8')).replace("'./coordinateScale'",JSON.stringify(scaleURL)).replace("'./distributionPresentation'",JSON.stringify(distributionURL)),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {brushMode,brushSelection,brushAreaWithAxisEndpoints,densitySelectionForDisplay,selectionLabel}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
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
 const payload={extended:true,data:[{x:'A',group:'G1'},{x:'A',group:'G2'},{x:'B',group:'G1'}],selections:[0,1,2].map(i=>({conditions:[{column:'category',operator:'in',values:[i<2?'A':'B']},{column:'segment',operator:'in',values:[i===1?'G2':'G1']}]}))};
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

test('native scatter and bubble brushes invert independent engineering factors without altering group policy',()=>{for(const kind of ['scatter','bubble']){const config={kind,x:'large',y:'tiny',group:'cohort'},data={x_axis_type:'value',y_axis_type:'value',data:[{x:-1.6e308,y:1e-320},{x:0,y:2e-320},{x:1.6e308,y:3e-320}]};const selection=brushSelection(config,data,{coordRange:[[-.1,1.7],[1.5,3.5]]});assert.equal(selection.conditions.length,2);assert.equal(selection.conditions[0].column,'large');assert.ok(Number.isFinite(selection.conditions[0].lower));assert.ok(selection.conditions[0].upper>=1.6e308);assert.ok(selection.conditions[1].lower>1e-320);assert.ok(selection.conditions[1].lower<=2e-320);assert.ok(selection.conditions[1].upper>=3e-320);assert.deepEqual(selection.bounds,[[-.1,1.7],[1.5,3.5]]);} });
test('native point brush inversion preserves empty MAX intervals and tiny rounding gaps',()=>{const config={kind:'scatter',x:'x',y:'y'},constant={x_axis_type:'value',data:[{x:Number.MAX_VALUE,y:2}]},empty=brushSelection(config,constant,{coordRange:[[1.85,1.89],[1,3]]});assert.deepEqual(empty.conditions[0],{column:'x',operator:'range',lower:0,upper:0,upper_inclusive:false});const tiny=brushSelection(config,{x_axis_type:'value',data:[{x:5e-324,y:1},{x:1e-323,y:2}]},{coordRange:[[.6,.9],[0,3]]});assert.deepEqual(tiny.conditions[0],{column:'x',operator:'range',lower:0,upper:0,upper_inclusive:false});});
test('mixed temporal/native point brush retains epoch bounds while only the numeric axis is inverse projected',()=>{const config={kind:'bubble',x:'date',y:'value'},data={x_axis_type:'time',y_axis_type:'value',data:[{x:1735689600000,y:-1.6e308},{x:1735776000000,y:1.6e308}]};const selection=brushSelection(config,data,{coordRange:[[1735689600000,1735776000000],[-1.7,0]]});assert.deepEqual(selection.conditions[0],{column:'date',operator:'range',lower:1735689600000,upper:1735776000000});assert.ok(selection.conditions[1].lower<=-1.6e308);assert.ok(Number.isFinite(selection.conditions[1].upper));});

test('physical brush coverage includes actual axis endpoints without inflating interior or outside intervals',()=>{
 const raw={coordRange:[[1.326,1.5999999999999996],[1.04,1.9999999999999998]],range:[[300,378],[35.00000000000001,80]],xAxisIndex:0},copy=structuredClone(raw),axes=[{values:[-1.6e308/1e308,1.6e308/1e308],pixels:[46,368]},{values:[1,2],pixels:[140,35]}];
 const corrected=brushAreaWithAxisEndpoints(raw,axes);assert.equal(corrected.coordRange[0][1],1.6e308/1e308);assert.equal(corrected.coordRange[1][1],2);assert.deepEqual(raw,copy);
 const choice=brushSelection({kind:'scatter',x:'x',y:'y'},{data:[{x:-1.6e308,y:1e-300},{x:1.6e308,y:2e-300}]},corrected);assert.ok(choice.conditions[0].upper>=1.6e308);assert.ok(choice.conditions[1].upper>=2e-300);
 const interior={...raw,range:[[300,360],[45,80]]};assert.deepEqual(brushAreaWithAxisEndpoints(interior,axes).coordRange,raw.coordRange);
 const beyondPixelUlp=brushAreaWithAxisEndpoints({...raw,range:[[300,360],[35.000000000000014,80]]},axes);assert.equal(beyondPixelUlp.coordRange[1][1],raw.coordRange[1][1]);
 const reverse={...raw,range:[[378,300],[80,25]]};assert.deepEqual(brushAreaWithAxisEndpoints(reverse,axes).coordRange,corrected.coordRange);
 const movedAxes=axes.map(axis=>({...axis,pixels:axis.pixels.map(pixel=>pixel+100)}));assert.deepEqual(brushAreaWithAxisEndpoints(raw,movedAxes).coordRange,raw.coordRange);
 const line={coordRange:[1,2],range:[0,10]};assert.equal(brushAreaWithAxisEndpoints(line,axes),line);
});

test('tiny KDE zero-origin measurement brush inverts its declared affine factor instead of filtering engineering values',()=>{
 const config={kind:'kde',x:'',y:'measurement'},data={data:[],distribution_summary:{measurement_origin_text:'0',measurement_coordinate_scale:1e-20}};
 const selection=brushSelection(config,data,{coordRange:[.68,1.27]});assert.ok(selection.conditions[0].lower>6e-21&&selection.conditions[0].lower<7e-21);assert.ok(selection.conditions[0].upper>1.2e-20&&selection.conditions[0].upper<1.3e-20);
 assert.equal(brushSelection(config,{...data,distribution_summary:{...data.distribution_summary,measurement_origin_text:'-0E-400'}},{coordRange:[.68,1.27]}).conditions[0].upper,selection.conditions[0].upper);
});

test('nonzero exact-origin KDE never mints rounded affine source predicates and retains original native group selections',()=>{
 const config={kind:'kde',x:'',y:'measurement',group:'cohort'},native={conditions:[{column:'cohort',operator:'in',values:['A']}]},data={data:[{x:.25,value:1}],distribution_summary:{measurement_origin_text:'9999999999999991.75',measurement_coordinate_scale:1},selections:[native]},before=structuredClone(data);
 assert.equal(brushMode(config,data),null);assert.equal(brushSelection(config,data,{coordRange:[0,.1]}),null);assert.deepEqual(data,before);assert.equal(data.selections[0],native);
 const underflowOrigin={...data,distribution_summary:{...data.distribution_summary,measurement_origin_text:'1e-400'}};assert.equal(brushMode(config,underflowOrigin),null);
});

test('constant-axis coordinate domains retain exact source values and use finite display padding across units',async()=>{
 const {coordinateDomain}=await import(scaleURL);
 for(const value of [1e16,-1e16,1e308,-1e308,Number.MAX_VALUE,-Number.MAX_VALUE,1e-320]){const d=coordinateDomain([value,value]);assert.equal(d.rawMin,value);assert.equal(d.rawMax,value);assert.ok(Number.isFinite(d.factor)&&d.factor>0);assert.ok(d.min<value/d.factor&&d.max>value/d.factor);}
 assert.deepEqual(coordinateDomain([0]),{factor:1,min:-.1,max:.1,rawMin:0,rawMax:0});
 assert.deepEqual(coordinateDomain([1,2]),{factor:1,min:1,max:2,rawMin:1,rawMax:2});assert.equal(coordinateDomain([2]).factor,1);
});
test('density2d constant strips inverse each numeric axis while original temporal coordinates stay unchanged',async()=>{
 const {coordinateDomain}=await import(scaleURL),config={kind:'density2d',x:'X',y:'Y'};
 for(const value of [1e16,1e308,Number.MAX_VALUE]){const d=coordinateDomain([value]),center=value/d.factor,data={x_axis_type:'value',y_axis_type:'value',data:[{x:value,x_end:value,y:value,y_end:value,value:10}]};
 const inside=brushSelection(config,data,{coordRange:[[center-.01,center+.01],[center-.01,center+.01]]});assert.ok(inside.conditions.every(c=>c.lower<=value&&c.upper>=value));
 const outside=brushSelection(config,data,{coordRange:[[d.max-.03,d.max-.01],[center-.01,center+.01]]}).conditions[0];assert.ok(outside.upper_inclusive===false||outside.lower>value||outside.upper<value);}
 const data={x_axis_type:'time',y_axis_type:'value',data:[{x:1735689600000,x_end:1735776000000,y:1e308,y_end:1e308,value:10}]};const result=brushSelection(config,data,{coordRange:[[1735689600000,1735776000000],[.99,1.01]]});assert.deepEqual(result.conditions[0],{column:'X',operator:'range',lower:1735689600000,upper:1735776000000});assert.ok(result.conditions[1].lower<=1e308&&result.conditions[1].upper>=1e308);
});

test('tight Float64 density offsets preserve representable inverse intervals',async()=>{
 const {densityCoordinateDomain,projectedInterval}=await import(scaleURL);
 for(const origin of [1e16,-1e16]){
  const values=[origin,origin+2,origin+4],d=densityCoordinateDomain(values);assert.equal(d.origin,origin);assert.equal(d.factor,1);assert.equal(d.min,0);assert.equal(d.max,4);
  assert.deepEqual(projectedInterval([.5,1.5],1,origin),{lower:0,upper:0,upper_inclusive:false});
  assert.deepEqual(projectedInterval([0,2],1,origin),{lower:origin,upper:origin+2});
  const data={data:[{x:origin,x_end:origin+2,y:origin,y_end:origin+4,value:1},{x:origin+2,x_end:origin+4,y:origin,y_end:origin+4,value:2}]};
  const selection=brushSelection({kind:'density2d',x:'X',y:'Y'},data,{coordRange:[[0,2],[2,4]]});assert.equal(selection.conditions[0].lower,origin);assert.equal(selection.conditions[0].upper,origin+2);assert.equal(selection.conditions[1].lower,origin+2);assert.equal(selection.conditions[1].upper,origin+4);
 }
 for(const values of [[0,4],[-1e308,1e308],[Number.MAX_VALUE],[1e-320]])assert.equal(densityCoordinateDomain(values).origin,0);
});

test('density brush replay follows current origins while retaining raw filters',async()=>{

 const config={kind:'density2d',x:'X',y:'Y'},selection={conditions:[{column:'X',operator:'range',lower:1e16+2,upper:1e16+2},{column:'Y',operator:'range',lower:1,upper:1}],bounds:[[1,3],[.9,1.1]]};
 const data={data:[{x:1e16+2,x_end:1e16+4,y:1,y_end:1}]},shown=densitySelectionForDisplay(config,data,selection);
 assert.deepEqual(shown.bounds[0],[0,0]);assert.equal(shown.conditions,selection.conditions);assert.deepEqual(selection.bounds,[[1,3],[.9,1.1]]);
});

test('tight density range chips retain distinct original Float64 endpoints without changing filters',()=>{
 for(const values of [[1e16,1e16+2,1e16+4],[-1e16,-1e16+2,-1e16+4],[1e308,1e308+2e292,1e308+4e292]]){
  const config={kind:'density2d',x:'X',y:'Y'},conditions=[{column:'X',operator:'range',lower:values[1],upper:values[2]}],before=structuredClone(conditions),data={data:[{x:values[0],x_end:values[1],y:0,y_end:1},{x:values[1],x_end:values[2],y:0,y_end:1}]};
  assert.equal(selectionLabel(conditions,config,data),`X: ${String(values[1])}–${String(values[2])}`);assert.deepEqual(conditions,before);
 }
 const conditions=[{column:'X',operator:'range',lower:1.12345678,upper:2.98765432}],data={data:[{x:1,x_end:3,y:0,y_end:1}]};assert.equal(selectionLabel(conditions,{kind:'density2d',x:'X',y:'Y'},data),'X: 1.12346–2.98765');assert.equal(selectionLabel(conditions,{kind:'scatter',x:'X',y:'Y'},data),'X: 1.12346–2.98765');
 const date={column:'X',operator:'range',lower:1735689600000,upper:1735776000000};assert.match(selectionLabel([date],{kind:'density2d',x:'X',y:'Y'},{...data,x_axis_type:'time'}),/2025-01-01T00:00:00.000Z/);
});

test('ordinary scaled numeric X brushes invert original source coordinates including horizontal dimension swaps',()=>{
 const xs=[-1.6e308,0,1.6e308],selections=xs.map(x=>({conditions:[{column:'Order',operator:'range',lower:x,upper:x}]}));
 for(const kind of ['line','area','bar','horizontal','grouped','stacked','interval','waterfall','combo','bullet','percent_stacked']){
  const config={kind,x:'Order',y:'Amount'},data={x_axis_type:'value',data:xs.map(x=>({x,value:1})),selections},before=structuredClone(data),selection=brushSelection(config,data,{coordRange:[-.5,.5]});
  assert.equal(selection.conditions[0].column,'Order');assert.ok(selection.conditions[0].lower<-4.9e307&&selection.conditions[0].upper>4.9e307);assert.deepEqual(xs.filter(x=>x>=selection.conditions[0].lower&&x<=selection.conditions[0].upper),[0]);assert.equal(selection.bounds,undefined);assert.deepEqual(data,before);
 }
 const time={x_axis_type:'time',data:[{x:1735689600000,value:1}],selections:[selections[0]]};assert.deepEqual(brushSelection({kind:'line',x:'Order',y:'Amount'},time,{coordRange:[1735689600000,1735776000000]}).conditions[0],{column:'Order',operator:'range',lower:1735689600000,upper:1735776000000});
});

test('matrix rectangle groups retain native NULL versus literal display labels and typed server identities',()=>{
 const config={kind:'matrix_heatmap',x:'Category',group:'Group',y:'Amount'},groups=[['(결측)',null],['"(결측)"','(결측)'],['number',1],['text','1'],['boolean',false],['""','']],data={extended:true,x_axis_type:'category',data:groups.map(([group])=>({x:'A',label:'A',group,value:2})),selections:groups.map(([,value])=>({conditions:[{column:'Category',operator:'in',values:['A']},{column:'Group',operator:'in',values:[value]}]}))},before=structuredClone(data);
 const one=brushSelection(config,data,{coordRange:[[-.4,.4],[-.4,.4]]});assert.deepEqual(one.conditions,[{column:'Category',operator:'in',values:['A']},{column:'Group',operator:'in',values:[null]}]);
 const literal=brushSelection(config,data,{coordRange:[[-.4,.4],[.6,1.4]]});assert.deepEqual(literal.conditions[1].values,['(결측)']);
 const all=brushSelection(config,data,{coordRange:[[-.4,.4],[-.4,5.4]]});assert.deepEqual(all.conditions[1].values,[null,'(결측)',1,'1',false,'']);assert.deepEqual(data,before);
});

test('matrix group ranges union only contiguous native intervals and reject unsupported overbroad combinations',()=>{
 const config={kind:'matrix_heatmap',x:'Category',group:'Group',y:'Amount'},base={extended:true,x_axis_type:'category',data:[{x:'A',label:'A',group:'January',value:1},{x:'A',label:'A',group:'February',value:1}]},choice=(lower,upper)=>({conditions:[{column:'Category',operator:'in',values:['A']},{column:'Group',operator:'range',lower,upper,upper_inclusive:false}]}),area={coordRange:[[-.4,.4],[-.4,1.4]]};
 const contiguous={...base,selections:[choice(10,20),choice(20,30)]};assert.deepEqual(brushSelection(config,contiguous,area).conditions[1],{column:'Group',operator:'range',lower:10,upper:30,upper_inclusive:false});
 assert.equal(brushSelection(config,{...base,selections:[choice(10,20),choice(40,50)]},area),null);
 assert.equal(brushSelection(config,{...base,selections:[choice(10,20),{conditions:[{column:'Category',operator:'in',values:['A']},{column:'Group',operator:'in',values:['other']}]}]},area),null);
 assert.equal(brushSelection(config,{...base,selections:[choice(10,20),{conditions:[{column:'Category',operator:'in',values:['A']}]}]},area),null);
 const many={extended:true,x_axis_type:'category',data:Array.from({length:201},(_,i)=>({x:'A',label:'A',group:String(i),value:1})),selections:Array.from({length:201},(_,i)=>({conditions:[{column:'Category',operator:'in',values:['A']},{column:'Group',operator:'in',values:[String(i)]}]}))};assert.equal(brushSelection(config,many,{coordRange:[[-.4,.4],[-.4,200.4]]}),null);
});
