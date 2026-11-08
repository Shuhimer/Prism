import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from 'typescript';
const source=await readFile(new URL('../../src/features/charts/builderContract.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {chartXAxis,changeChartInput,chartInputIssues,chartDefaults,chartComputation,chartQueryKey,chartResultKey}=await import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));
const config={kind:'bar',title:'Revenue',color:'#123456',x:'group',y:'value',aggregation:'sum',cross_filters:[{column:'region',operator:'in',values:['East']}]};
test('presentation edits do not recompute data, computational changes do',()=>{
 assert.equal(chartQueryKey(config),chartQueryKey({...config,title:'Edited',color:'#abcdef'}));
 assert.equal(chartComputation(config).title,undefined);assert.equal(chartComputation(config).color,undefined);
 for(const patch of [{kind:'scatter'},{x:'time'},{aggregation:'mean'},{cross_filters:[]},{metric:{id:'metric',version:2}},{time_zone:'Asia/Seoul'}])assert.notEqual(chartQueryKey(config),chartQueryKey({...config,...patch}));
 assert.equal(chartQueryKey(config),chartQueryKey(Object.fromEntries(Object.entries(config).reverse())));
});

test('computed results are tied to the dataset version and mapping, not visual labels',()=>{
 const original=chartResultKey('dataset','version-1',config);
 assert.equal(original,chartResultKey('dataset','version-1',{...config,title:'New'}));
 for(const [id,version,settings] of [['other','version-1',config],['dataset','version-2',config],['dataset','version-1',{...config,y:'other'}]])assert.notEqual(original,chartResultKey(id,version,settings));
});
const dataset={columns:[['group','VARCHAR',false],['region','VARCHAR',false],['time','TIMESTAMP',false],['value','DOUBLE',true],['other','DOUBLE',true],['low','DOUBLE',true],['high','DOUBLE',true],['target','DOUBLE',true]].map(([name,dtype,numeric])=>({name,dtype,numeric}))};
test('chart defaults use meaningful named roles and retain compatible time and population settings',()=>{
 const interval=chartDefaults(config,'interval',dataset);assert.equal(interval.lower,'low');assert.equal(interval.upper,'high');
 assert.equal(chartDefaults(config,'bullet',dataset).target,'target');
 const line={...config,kind:'line',x:'time',x_type:'time',time_unit:'month'};
 assert.equal(chartDefaults(line,'area',dataset).time_unit,'month');
 assert.equal(chartDefaults(line,'scatter',dataset).time_unit,'raw');
 assert.equal(chartDefaults({...config,kind:'scatter',point_mode:'full'},'bubble',dataset).point_mode,'full');
 assert.notEqual(chartDefaults(config,'scatter',dataset).x,config.y);
 assert.equal(chartDefaults(config,'sankey',dataset).group,'region');
});
test('text-only count charts remain valid and missing optional group stays optional',()=>{
 const text={columns:dataset.columns.filter(column=>['group','region'].includes(column.name))};
 const result=chartDefaults({...config,aggregation:'count',y:'group'},'pie',text);assert.equal(result.y,'group');assert.equal(result.aggregation,'count');
 const numeric={columns:dataset.columns.filter(column=>column.numeric)};
 assert.equal(chartDefaults(config,'box',numeric).x,'');
 assert.equal(chartDefaults(config,'bullet',{columns:[{name:'value',numeric:true,dtype:'DOUBLE'}]}).target,'');
});
test('all 34 chart defaults satisfy metadata contracts on a compatible dataset',()=>{
 const columns=[...dataset.columns,{name:'longitude',dtype:'DOUBLE',numeric:true},{name:'latitude',dtype:'DOUBLE',numeric:true}];
 for(const kind of ['line','area','bar','horizontal','stacked','scatter','bubble','histogram','box','pie','donut','heatmap','radar','funnel','treemap','waterfall','grouped','percent_stacked','stacked_area','multi_line','combo','matrix_heatmap','density2d','violin','kde','interval','pareto','bullet','sankey','sunburst','calendar','parallel','scatter_matrix','geo']){
  const mapped=chartDefaults({...config,bins:15,filter_column:'',filter_value:''},kind,{columns});
  assert.deepEqual(chartInputIssues(mapped,{columns}),[],kind);
 }
});
test('invalid roles and settings are explained before querying',()=>{
 for(const [patch,message] of [[{kind:'interval',lower:'',upper:''},'bounds'],[{kind:'bullet',target:''},'target'],[{kind:'scatter',x:'group'},'Point X'],[{kind:'parallel',dimensions:['value']},'dimensions'],[{kind:'line',x:'time',time_zone:'Invalid/Zone'},'IANA'],[{max_points:0},'Point limits'],[{bandwidth:Infinity},'Bandwidth'],[{filter_column:'value',filter_op:'gt',filter_value:'NaN'},'finite numeric']])assert.ok(chartInputIssues({...config,...patch},dataset).some(issue=>issue.includes(message)),message);
});
test('mapping edits remove contradictory roles without changing unrelated settings',()=>{
 const grouped=changeChartInput({...config,kind:'line',measures:['other']},dataset,'group','region');
 assert.equal(grouped.series_mode,'group');assert.deepEqual(grouped.measures,[]);
 assert.equal(changeChartInput(grouped,dataset,'group','').series_mode,'single');
 assert.deepEqual(changeChartInput({...config,measures:['other']},dataset,'y','other').measures,[]);
 assert.equal(changeChartInput({...config,kind:'line',x:'time',time_unit:'month'},dataset,'x','group').time_unit,'raw');
 assert.equal(changeChartInput({...config,y:'group',aggregation:'count'},dataset,'aggregation','sum').y,'value');
 assert.equal(chartDefaults({...config,y:'group',aggregation:'count'},'pie',dataset).y,'group');
 assert.ok(chartInputIssues({...config,time_zone:''},dataset).some(message=>message.includes('IANA')));
 assert.ok(chartInputIssues({...config,filter_column:'value',filter_op:'gt',filter_value:' '},dataset).some(message=>message.includes('finite')));
});

test('category sorting follows the effective axis including explicit overrides',()=>{
 assert.equal(chartXAxis({...config,kind:'line',x:'value'},dataset),'value');
 assert.equal(chartXAxis({...config,kind:'line',x:'value',x_type:'category'},dataset),'category');
 assert.equal(chartXAxis({...config,kind:'bar',x:'time'},dataset),'time');
 assert.equal(chartXAxis({...config,kind:'bar',x:'time',x_type:'category'},dataset),'category');
 assert.equal(chartXAxis({...config,kind:'bar',x:'value'},dataset),'category');
});


test('unfinished numeric chart edits block calculation instead of using previous defaults',()=>{
 for(const max_points of [Number.NaN,0,-1,1.5,1000000001])assert.ok(chartInputIssues({...config,kind:'scatter',x:'value',max_points},dataset).some(issue=>issue.includes('Point limits')));
 for(const bandwidth of [Number.NaN,-1,Infinity])assert.ok(chartInputIssues({...config,kind:'kde',bandwidth},dataset).some(issue=>issue.includes('Bandwidth')));
 assert.deepEqual(chartInputIssues({...config,kind:'kde',bandwidth:0},dataset),[]);
});

test('leaving a numeric role releases invalid values that are no longer editable',()=>{
 const partial={...config,kind:'scatter',x:'value',max_points:NaN,bandwidth:NaN};
 assert.deepEqual(chartInputIssues(changeChartInput({...partial,bandwidth:0},dataset,'point_mode','full'),dataset),[]);
 const next=chartDefaults(partial,'bar',dataset);
 assert.deepEqual(chartInputIssues(next,dataset),[]);
 assert.equal(next.max_points,undefined);assert.equal(next.bandwidth,0);
});
