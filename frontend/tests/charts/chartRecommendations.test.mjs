import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const load=async path=>import('data:text/javascript;base64,'+Buffer.from(ts.transpileModule(await readFile(new URL(path,import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText).toString('base64'));
const {rankChartColumns,recommendChartColumns:recommend}=await load('../../src/features/charts/chartRecommendations.ts');
const base={kind:'bar',title:'Test',x:'',y:'',group:'',size:'',aggregation:'sum',bins:15,color:'#123456',filter_column:'',filter_op:'eq',filter_value:''};
const col=(name,dtype='DOUBLE',extra={})=>({name,dtype,numeric:dtype==='DOUBLE',missing:0,unique:20,...extra});
const dataset=(columns,summary=[])=>({id:'data',name:'Data',created_at:'',rows:100,columns,summary,preview:[]});
const data=dataset([col('value'),col('second'),col('third'),col('label','VARCHAR',{unique:5}),col('facet','VARCHAR',{unique:3}),col('time','TIMESTAMP')]);
const kinds=['bar','line','area','horizontal','stacked','scatter','bubble','histogram','box','pie','donut','heatmap','radar','funnel','treemap','waterfall','grouped','percent_stacked','stacked_area','multi_line','combo','matrix_heatmap','density2d','violin','kde','interval','pareto','bullet','sankey','sunburst','calendar','parallel','scatter_matrix','geo','ecdf','dumbbell','mosaic','candlestick','bland_altman','bump','acf','gantt','network','qq','missingness','pacf','forest'];
const needsMeaning=new Set(['interval','bullet','sankey','sunburst','geo','dumbbell','candlestick','bland_altman','bump','gantt','network','forest']);
test('every one of the 47 catalog kinds recommends compatible metadata roles or explicit missing semantic roles',()=>{
 assert.equal(kinds.length,47);
 for(const kind of kinds){
  const result=recommend({...base,kind},data);
  assert.equal(result.config.kind,kind);
  assert.ok(result.notes.some(note=>note.includes('persisted')));
  assert.equal(result.confidence,needsMeaning.has(kind)?'needs-confirmation':'metadata',kind);
  assert.equal(result.missingRoles.length>0,needsMeaning.has(kind),kind);
  if(['histogram','kde','ecdf','qq','box','violin'].includes(kind))assert.equal(result.config.y,'value',kind);
  if(['acf','pacf'].includes(kind)){assert.equal(result.config.x,'time');assert.equal(result.config.y,'value');}
  if(['heatmap','parallel','scatter_matrix','sunburst','missingness'].includes(kind))assert.ok(result.config.dimensions.length>=2,kind);
  if(['stacked','grouped','percent_stacked','stacked_area','multi_line','matrix_heatmap'].includes(kind))assert.equal(result.config.group,'facet',kind);
 }
});
test('catalog test covers the current authoritative chartKinds declaration',async()=>{
 const source=await readFile(new URL('../../src/types.ts',import.meta.url),'utf8');
 const actual=[...source.match(/export const chartKinds = \[([^\]]+)\]/)[1].matchAll(/'([^']+)'/g)].map(m=>m[1]);
 assert.deepEqual(kinds,actual);
});
test('ordinary bar histogram and scatter receive useful distinct compatible mappings',()=>{
 assert.equal(recommend(base,data).config.x,'label');assert.equal(recommend(base,data).config.y,'value');
 assert.equal(recommend({...base,kind:'histogram'},data).config.y,'value');
 const scatter=recommend({...base,kind:'scatter'},data).config;assert.equal(scatter.x,'value');assert.equal(scatter.y,'second');
});
test('ranks all 300 columns with count coverage and variation, including useful columns at the end',()=>{
 const columns=Array.from({length:298},(_,i)=>col('constant_'+i,'DOUBLE',{unique:1}));
 columns.push(col('sparse','DOUBLE',{missing:95}),col('useful'));
 const wide=dataset(columns,[{column:'sparse',count:5,std:1,min:0,max:1},{column:'useful',count:100,std:5,min:0,max:10}]);
 assert.equal(recommend({...base,kind:'histogram'},wide).config.y,'useful');
 const mixed=dataset([col('a'),col('b')],[{column:'a',count:90,std:10,min:0,max:30},{column:'b',count:100,std:1,min:0,max:3}]);
 assert.equal(recommend({...base,kind:'qq'},mixed).config.y,'b');
});
test('constant summary metadata loses to varying columns even when distinct estimates tie',()=>{
 const d=dataset([col('constant'),col('varying')],[{column:'constant',count:100,std:0,min:2,max:2},{column:'varying',count:100,std:2,min:0,max:3}]);
 assert.equal(recommend({...base,kind:'histogram'},d).config.y,'varying');
});
test('never accesses preview and excludes null, internal identity, nested and unusable measurements',()=>{
 const d=dataset([col('__prism_row_id'),col('empty','DOUBLE',{missing:100}),col('object','STRUCT(a INTEGER)'),col('list','DOUBLE[]',{numeric:true}),col('value')]);
 Object.defineProperty(d,'preview',{get(){throw new Error('must not inspect preview');}});
 assert.equal(recommend({...base,kind:'qq'},d).config.y,'value');
 const empty=recommend({...base,kind:'qq'},dataset([col('empty','DOUBLE',{missing:100})]));
 assert.equal(empty.confidence,'unavailable');assert.equal(empty.config.y,'');
 const noRows=recommend(base,{...data,rows:0});assert.equal(noRows.confidence,'unavailable');
});
test('time-only coordinates work for points while ordered ACF still needs a numeric measurement',()=>{
 const dates=dataset([col('a','TIMESTAMP'),col('b','DATE')]);
 const scatter=recommend({...base,kind:'scatter'},dates);assert.equal(scatter.confidence,'metadata');assert.notEqual(scatter.config.x,scatter.config.y);
 assert.equal(recommend({...base,kind:'acf'},dates).confidence,'unavailable');
 const one=dataset([col('number')]);assert.equal(recommend({...base,kind:'acf'},one).confidence,'unavailable');
});
test('numeric columns are never invented as business labels, bounds, target or OHLC by name',()=>{
 const d=dataset(['open','close','low','high','target','estimate','longitude','latitude'].map(name=>col(name)));
 for(const [kind,fields] of [['candlestick',['y','secondary_y','lower','upper']],['interval',['lower','upper']],['bullet',['target']],['geo',['x','y']],['forest',['x','y','lower','upper']],['gantt',['x','y','group']]]){
  const r=recommend({...base,kind},d);for(const field of fields)assert.equal(r.config[field],'',`${kind}.${field}`);assert.ok(r.missingRoles.length,kind);
 }
});
test('preserves valid user choices including constant fields and meaningful semantic mappings',()=>{
 const original={...base,kind:'interval',x:'facet',y:'third',lower:'value',upper:'second',group:'label'};
 const before=JSON.stringify(original);const r=recommend(original,data);assert.deepEqual(r.missingRoles,['confirm lower and upper bound semantics']);assert.equal(r.confidence,'needs-confirmation');
 for(const key of ['x','y','lower','upper','group'])assert.equal(r.config[key],original[key]);assert.equal(JSON.stringify(original),before);
 const constant=dataset([col('chosen','DOUBLE',{unique:1}),col('variable')]);assert.equal(recommend({...base,kind:'qq',y:'chosen'},constant).config.y,'chosen');
 const multi=recommend({...base,kind:'multi_line',x:'time',y:'third',measures:['second','value']},data).config;
 assert.deepEqual(multi.measures,['second','value']);assert.equal(multi.group,'');
});
test('ties retain source order',()=>{
 assert.equal(recommend({...base,kind:'histogram'},data).config.y,'value');
});
test('missingness intentionally includes empty and nested original columns',()=>{
 const d=dataset([col('empty','DOUBLE',{missing:100}),col('nested','STRUCT(a INTEGER)')]);
 assert.deepEqual(recommend({...base,kind:'missingness'},d).config.dimensions,['empty','nested']);
});
test('complete metadata mappings satisfy native preflight for every nonsemantic chart',async()=>{
 const {chartInputIssues}=await load('../../src/features/charts/builderContract.ts');
 for(const kind of kinds.filter(kind=>!needsMeaning.has(kind)))assert.deepEqual(chartInputIssues(recommend({...base,kind},data).config,data),[],kind);
});
test('compact category preference does not displace a valid user label or optional point size',()=>{
 const d=dataset([col('identifier','VARCHAR',{unique:100}),col('category','VARCHAR',{unique:4}),col('measurement'),col('other')]);
 assert.equal(recommend(base,d).config.x,'category');
 assert.equal(recommend({...base,x:'identifier'},d).config.x,'identifier');
 const point=recommend({...base,kind:'bubble'},d);assert.equal(point.confidence,'metadata');assert.ok(point.config.size);
 const self=recommend({...base,kind:'scatter'},dataset([col('only')]));assert.equal(self.confidence,'metadata');
});
test('missingness evaluates all persisted missing counts before applying the dimension limit',()=>{
 const columns=Array.from({length:300},(_,i)=>col('c'+i));columns[299]={...columns[299],missing:50};
 const result=recommend({...base,kind:'missingness'},dataset(columns));
 assert.equal(result.config.dimensions[0],'c299');assert.equal(result.config.dimensions.length,8);
});
test('explicit numeric category codes survive specialized label mappings and scalar hierarchy dimensions',()=>{
 const d=dataset([col('code'),col('other_code'),col('measure'),col('start','TIMESTAMP'),col('end','TIMESTAMP')]);
 const forest=recommend({...base,kind:'forest',x:'code',y:'measure',lower:'code',upper:'other_code'},d);
 assert.equal(forest.config.x,'code');assert.deepEqual(forest.missingRoles,['confirm estimate labels and interval semantics']);
 const gantt=recommend({...base,kind:'gantt',group:'code',x:'start',y:'end'},d);assert.equal(gantt.config.group,'code');
 const bump=recommend({...base,kind:'bump',x:'start',y:'measure',group:'code'},d);assert.equal(bump.config.group,'code');
 const hierarchy=recommend({...base,kind:'sunburst',dimensions:['code','start']},d);assert.deepEqual(hierarchy.config.dimensions,['code','start']);
 assert.equal(recommend({...base,kind:'forest'},d).config.x,'');
 const dates=dataset([col('start','TIMESTAMP'),col('end','TIMESTAMP')]);
 const bubble=recommend({...base,kind:'bubble'},dates);assert.equal(bubble.confidence,'metadata');assert.equal(bubble.config.size,'');
});
test('all 47 chart mappings pass native metadata preflight when users supply semantic roles',async()=>{
 const {chartInputIssues}=await load('../../src/features/charts/builderContract.ts');
 const supplied={
  interval:{lower:'second',upper:'third'},bullet:{target:'second'},geo:{x:'value',y:'second'},
  candlestick:{x:'time',y:'value',secondary_y:'second',lower:'value',upper:'third'},
  gantt:{x:'time',y:'time',group:'label'},forest:{x:'label',y:'value',lower:'second',upper:'third'},
  dumbbell:{secondary_y:'second'}
 };
 for(const kind of kinds){
  const r=recommend({...base,kind,...supplied[kind]},data);
  assert.deepEqual(chartInputIssues(r.config,data),[],kind);
  if(needsMeaning.has(kind))assert.equal(r.confidence,'needs-confirmation',kind);
 }
});
test('explicit generic remapping ranks all 300 columns while default mode preserves current axes',()=>{
 const columns=Array.from({length:298},(_,i)=>col('constant_'+i,'DOUBLE',{unique:1}));
 columns.push(col('useful_label','VARCHAR',{unique:4}),col('useful_measure'));
 const d=dataset(columns);
 const original={...base,x:'constant_0',y:'constant_1'};
 const preserved=recommend(original,d);assert.equal(preserved.config.x,'constant_0');assert.equal(preserved.config.y,'constant_1');
 const remapped=recommend(original,d,{remapGeneric:true});assert.equal(remapped.config.x,'useful_label');assert.equal(remapped.config.y,'useful_measure');
 assert.equal(remapped.suggested.y,'useful_measure');assert.equal(original.y,'constant_1');
 const sparse=dataset([col('sparse','DOUBLE',{missing:99}),col('complete')]);
 assert.equal(recommend({...base,kind:'histogram',y:'sparse'},sparse,{remapGeneric:true}).config.y,'complete');
});
test('explicit generic remapping retains supplied specialized semantic axes and confirmation',()=>{
 for(const [kind,patch,fields] of [
  ['forest',{x:'facet',y:'third',lower:'value',upper:'second'},['x','y','lower','upper']],
  ['geo',{x:'second',y:'third'},['x','y']],
  ['candlestick',{x:'time',y:'third',secondary_y:'second',lower:'value',upper:'second'},['x','y','secondary_y','lower','upper']],
  ['gantt',{x:'time',y:'time',group:'facet'},['x','y','group']],
  ['interval',{lower:'second',upper:'third'},['lower','upper']],
  ['bullet',{target:'third'},['target']]
 ]){
  const result=recommend({...base,kind,...patch},data,{remapGeneric:true});
  for(const field of fields)assert.equal(result.config[field],patch[field],`${kind}.${field}`);
  assert.equal(result.confidence,'needs-confirmation',kind);
 }
});

test('review omits empty array normalization but keeps meaningful clearing of selected roles',()=>{
 const normalized=recommend({...base,measures:undefined,dimensions:undefined},data);
 assert.equal(Object.hasOwn(normalized.suggested,'measures'),false);
 assert.equal(Object.hasOwn(normalized.suggested,'dimensions'),false);
 const cleared=recommend({...base,kind:'acf',x:'time',y:'value',measures:['second'],dimensions:['third']},data);
 assert.deepEqual(cleared.suggested.measures,[]);
 assert.deepEqual(cleared.suggested.dimensions,[]);
});

test('reusing the dataset ranking preserves the mapping for all chart types and the latest display settings',()=>{
 const ranking=rankChartColumns(data);
 for(const kind of kinds){
  const chart={...base,kind,title:'Updated title',color:'#80b0c0'};
  assert.deepEqual(recommend(chart,data,{remapGeneric:true,ranking}),recommend(chart,data,{remapGeneric:true}),kind);
 }
});
