import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/features/charts/builderContract.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {chartXAxis,changeChartInput,swapChartAxes,categoryBarShortcuts,rankCategoryBars,rotateCategoryBars,chartInputIssues,chartDefaults,chartComputation,chartQueryKey,chartResultKey,chartRenderKey,chartAvailability,chartColumnAllowed}=await import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));
const config={kind:'bar',title:'Revenue',color:'#123456',x:'group',y:'value',aggregation:'sum',cross_filters:[{column:'region',operator:'in',values:['East']}]};
test('point axis swap moves coordinates and their presentation settings together',()=>{
 for(const kind of ['scatter','bubble','density2d']){
  const original={...config,kind,x:'time',y:'value',x_type:'time',time_unit:'raw',presentation:{axis_limits:{x:{min:1},y:{max:10}},reference_line:{axis:'y',value:5},hide_gridlines:true}};
  const swapped=swapChartAxes(original);
  assert.equal(swapped.x,'value');assert.equal(swapped.y,'time');assert.equal(swapped.x_type,'auto');
  assert.deepEqual(swapped.presentation,{axis_limits:{x:{max:10},y:{min:1}},reference_line:{axis:'x',value:5},hide_gridlines:true});
  assert.notEqual(chartQueryKey(original),chartQueryKey(swapped));
  assert.deepEqual(swapChartAxes(swapped).presentation,original.presentation);
 }
 for(const invalid of [config,{...config,kind:'scatter',x:''},{...config,kind:'scatter',x:'value'},{...config,kind:'scatter',metric:{id:'m',version:1}}])assert.equal(swapChartAxes(invalid),invalid);
});
test('canvas identity excludes the heading but includes every present and future display setting',()=>{
 assert.equal(chartRenderKey(config),chartRenderKey({...config,title:'Edited'}));
 assert.equal(chartRenderKey(config),chartRenderKey(Object.fromEntries(Object.entries(config).reverse())));
 for(const patch of [{color:'#abcdef'},{x:'other'},{secondary_y:'profit'},{forest_reference:1},{time_zone:'Asia/Seoul'},{future_display_option:true}])assert.notEqual(chartRenderKey(config),chartRenderKey({...config,...patch}));
});
test('presentation edits do not recompute data, computational changes do',()=>{
 assert.equal(chartQueryKey(config),chartQueryKey({...config,title:'Edited',color:'#abcdef'}));
 const generated={...config,auto_title:true};
 assert.equal(chartQueryKey(generated),chartQueryKey(config));
 assert.equal(chartRenderKey(generated),chartRenderKey(config));
 assert.equal(chartComputation(generated).auto_title,undefined);
 assert.equal(chartComputation(config).title,undefined);assert.equal(chartComputation(config).color,undefined);
 for(const patch of [{kind:'scatter'},{x:'time'},{aggregation:'mean'},{cross_filters:[]},{metric:{id:'metric',version:2}},{time_zone:'Asia/Seoul'}])assert.notEqual(chartQueryKey(config),chartQueryKey({...config,...patch}));
 assert.equal(chartQueryKey(config),chartQueryKey(Object.fromEntries(Object.entries(config).reverse())));
});

test('computed results are tied to the dataset version and mapping, not visual labels',()=>{
 const original=chartResultKey('dataset','version-1',config);
 assert.equal(original,chartResultKey('dataset','version-1',{...config,title:'New'}));
 for(const [id,version,settings] of [['other','version-1',config],['dataset','version-2',config],['dataset','version-1',{...config,y:'other'}]])assert.notEqual(original,chartResultKey(id,version,settings));
});

test('specialized chart queries preserve the relationship revision in request and cache identity',()=>{
 for(const kind of ['forest','pacf','missingness','qq','network']){
  const original={...config,kind,related_filters:[{dataset_id:'source',filters:[]}],relationship_revision:7};
  assert.equal(chartComputation(original).relationship_revision,7,kind);
  assert.notEqual(chartQueryKey(original),chartQueryKey({...original,relationship_revision:8}),kind);
  assert.deepEqual(chartComputation(original).related_filters,original.related_filters,kind);
 }
});
const dataset={columns:[['group','VARCHAR',false],['region','VARCHAR',false],['time','TIMESTAMP',false],['value','DOUBLE',true],['other','DOUBLE',true],['low','DOUBLE',true],['high','DOUBLE',true],['target','DOUBLE',true]].map(([name,dtype,numeric])=>({name,dtype,numeric}))};
test('bar preview shortcuts rank and rotate category bars while preserving the mapping',()=>{
 const original={...config,presentation:{axis_limits:{y:{min:0,max:10}},reference_line:{axis:'y',value:5}}};
 assert.equal(categoryBarShortcuts(original,dataset),true);
 for(const patch of [{kind:'line'},{x:'time'},{kind:'horizontal',x:'time'},{x:'value',x_type:'value'},{x:'missing'}])assert.equal(categoryBarShortcuts({...original,...patch},dataset),false);
 const ranked=rankCategoryBars(original);assert.equal(ranked.sort_by,'value');assert.equal(ranked.sort_desc,true);
 assert.equal(rankCategoryBars(ranked).sort_desc,false);
 const horizontal=rotateCategoryBars(ranked);assert.equal(horizontal.kind,'horizontal');assert.equal(horizontal.x,original.x);assert.equal(horizontal.y,original.y);assert.equal(horizontal.sort_desc,true);assert.deepEqual(horizontal.cross_filters,original.cross_filters);
 assert.deepEqual(horizontal.presentation,{axis_limits:{x:{min:0,max:10}},reference_line:{axis:'x',value:5}});
 assert.deepEqual(rotateCategoryBars(horizontal),ranked);
});
const allKinds=(await readFile(new URL('../../src/types.ts',import.meta.url),'utf8')).match(/export const chartKinds = \[([^\]]+)/)[1].match(/'[^']+'/g).map(value=>value.slice(1,-1));
test('all 47 structural availability contracts use cached schema and coverage without raw rows',()=>{
 assert.equal(allKinds.length,47);
 for(const kind of allKinds){
  const source={...dataset,rows:100,columns:dataset.columns.map(c=>({...c,missing:0})),get preview(){throw Error('must not scan raw rows');}};
  assert.deepEqual(chartAvailability(kind,source),[],kind);
  assert.ok(chartAvailability(kind,{columns:source.columns,rows:0}).length||kind==='missingness',kind);
  const missing={rows:100,columns:source.columns.map(c=>({...c,missing:100}))};
  assert.ok(chartAvailability(kind,missing).length||kind==='missingness',kind);
 }
});
test('structural eligibility separates categorical/time/numeric data from unknown semantic roles',()=>{
 const text={rows:10,columns:[{name:'a',dtype:'VARCHAR',numeric:false,missing:0},{name:'b',dtype:'VARCHAR',numeric:false,missing:0}]};
 const time={rows:10,columns:[{name:'a',dtype:'TIMESTAMP',numeric:false,missing:0},{name:'b',dtype:'DATE',numeric:false,missing:0}]};
 for(const kind of ['bar','pie','mosaic','network','missingness','sunburst'])assert.deepEqual(chartAvailability(kind,text),[],kind);
 for(const kind of ['scatter','histogram','acf','candlestick','calendar','heatmap','forest'])assert.ok(chartAvailability(kind,text).length,kind);
 for(const kind of ['scatter','bubble','density2d','parallel','scatter_matrix','calendar'])assert.deepEqual(chartAvailability(kind,time),[],kind);
 assert.ok(chartAvailability('gantt',time).length);
 const nums={rows:1,columns:[{name:'one',dtype:'DOUBLE',numeric:true,missing:0,unique:1}]};
 for(const kind of ['interval','bullet','forest','qq','histogram'])assert.deepEqual(chartAvailability(kind,nums),[],kind);
 assert.equal(chartDefaults(config,'bullet',nums).target,'');
 for(const kind of ['acf','pacf','bland_altman','dumbbell','heatmap'])assert.ok(chartAvailability(kind,nums).length,kind);
});
test('ordered-series defaults and dropdown roles require separate order and measurement columns',()=>{
 const source={columns:[{name:'value',numeric:true,dtype:'DOUBLE'},{name:'order',numeric:true,dtype:'INTEGER'}]};
 for(const kind of ['acf','pacf']){
  const mapped=chartDefaults({...config,x:'value',y:'value'},kind,source);
  assert.equal(mapped.x,'order');assert.deepEqual(chartInputIssues(mapped,source),[]);
  assert.ok(chartInputIssues({...mapped,x:'value'},source).some(issue=>issue.includes('distinct')));
  assert.equal(chartColumnAllowed(mapped,'x',source.columns[0]),false);
  assert.equal(chartColumnAllowed(mapped,'y',source.columns[1]),false);
  assert.ok(chartInputIssues({...mapped,group:'value'},source).length);
  assert.ok(chartInputIssues({...mapped,time_unit:'day'},source).length);
 }
});
test('typed dropdown roles exclude incompatible coordinates',()=>{
 const nested={name:'nested',numeric:false,dtype:'STRUCT(a INTEGER)'},date={name:'date',numeric:false,dtype:'DATE'},text={name:'category',numeric:false,dtype:'VARCHAR'},num={name:'value',numeric:true,dtype:'DOUBLE'};
 for(const kind of ['calendar','candlestick','gantt']){assert.equal(chartColumnAllowed({...config,kind},'x',date),true);assert.equal(chartColumnAllowed({...config,kind},'x',text),false);}
 for(const kind of ['network','mosaic','forest'])assert.equal(chartColumnAllowed({...config,kind},'x',nested),false);
 assert.equal(chartColumnAllowed({...config,kind:'scatter'},'y',date),true);
 assert.equal(chartColumnAllowed({...config,kind:'qq',aggregation:'count'},'y',text),false);
 assert.equal(chartColumnAllowed({...config,kind:'bar',aggregation:'count'},'y',text),true);
 assert.equal(chartColumnAllowed(config,'target',num),true);
});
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
test('all 47 chart defaults satisfy metadata contracts on a compatible dataset',()=>{
 const columns=[...dataset.columns,{name:'longitude',dtype:'DOUBLE',numeric:true},{name:'latitude',dtype:'DOUBLE',numeric:true}];
 for(const kind of ['line','area','bar','horizontal','stacked','scatter','bubble','histogram','box','pie','donut','heatmap','radar','funnel','treemap','waterfall','grouped','percent_stacked','stacked_area','multi_line','combo','matrix_heatmap','density2d','violin','kde','interval','pareto','bullet','sankey','sunburst','calendar','parallel','scatter_matrix','geo','ecdf','dumbbell','mosaic','candlestick','bland_altman','bump','acf','gantt','pacf','forest','missingness','network','qq']){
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

test('changing chart type retains compatible coordinates and clears inputs that have no role',()=>{
 const temporalPoints={...config,kind:'scatter',x:'value',y:'time',group:'region'};
 const bubble=chartDefaults(temporalPoints,'bubble',dataset);
 assert.equal(bubble.x,'value');
 assert.equal(bubble.y,'time');
 assert.equal(bubble.group,'region');
 const histogram=chartDefaults(temporalPoints,'histogram',dataset);
 assert.equal(histogram.x,'');
 assert.equal(histogram.y,'value');
 assert.equal(histogram.group,'');
 assert.deepEqual(chartInputIssues(histogram,dataset),[]);
});

test('ECDF maps numeric measure without category or aggregation requirements',()=>{
 const result=chartDefaults({...config,x:'time',x_type:'time',time_unit:'month',aggregation:'count',group:'region',bins:15},'ecdf',dataset);
 assert.equal(result.x,'');assert.equal(result.y,'value');assert.equal(result.group,'');assert.equal(result.bins,60);
 assert.equal(result.time_unit,'raw');assert.equal(result.x_type,'auto');
 assert.deepEqual(chartInputIssues(result,dataset),[]);
 assert.ok(chartInputIssues({...result,y:'group'},dataset).some(issue=>issue.includes('numeric Y')));
 assert.ok(chartInputIssues({...result,bins:0},dataset).some(issue=>issue.includes('resolution')));
 assert.equal(chartDefaults({...result,bins:20},'ecdf',dataset).bins,20);
});

test('dumbbell defaults use distinct complete-pair means and ignore stale count semantics',()=>{
 const mapped=chartDefaults({...config,aggregation:'count',secondary_y:'value',time_unit:'month'},'dumbbell',dataset);
 assert.equal(mapped.aggregation,'mean');assert.equal(mapped.secondary_y,'other');assert.equal(mapped.time_unit,'raw');
 assert.deepEqual(chartInputIssues(mapped,dataset),[]);
 assert.ok(chartInputIssues({...mapped,secondary_y:mapped.y},dataset).some(issue=>issue.includes('distinct numeric ending')));
 assert.ok(chartInputIssues({...mapped,aggregation:'sum'},dataset).some(issue=>issue.includes('complete-pair means')));
});

test('mosaic text-only defaults require two distinct scalar categories without numeric Y',()=>{
 const source={columns:[{name:'first',numeric:false,dtype:'VARCHAR'},{name:'second',numeric:false,dtype:'VARCHAR'},{name:'time',numeric:false,dtype:'TIMESTAMP'}]};
 const mapped=chartDefaults({...config,x:'time',y:'value',aggregation:'sum'},'mosaic',source);
 assert.equal(mapped.x,'first');assert.equal(mapped.group,'second');assert.equal(mapped.y,'');assert.equal(mapped.aggregation,'count');
 assert.deepEqual(chartInputIssues(mapped,source),[]);
 assert.ok(chartInputIssues({...mapped,group:'first'},source).some(issue=>issue.includes('distinct category')));
 assert.ok(chartInputIssues({...mapped,group:'time'},source).some(issue=>issue.includes('scalar categories')));
});

test('OHLC uses typed time and named numeric roles with a latest display window',()=>{
 const columns=[{name:'t',dtype:'TIMESTAMP',numeric:false},...['open','close','low','high'].map(name=>({name,dtype:'DOUBLE',numeric:true}))];
 const mapped=chartDefaults({...config,y:'missing',max_points:2},'candlestick',{columns});
 assert.equal(mapped.x,'t');assert.equal(mapped.y,'open');assert.equal(mapped.secondary_y,'close');assert.equal(mapped.lower,'low');assert.equal(mapped.upper,'high');assert.equal(mapped.max_points,5000);assert.equal(mapped.time_unit,'raw');
 assert.deepEqual(chartInputIssues(mapped,{columns}),[]);
 assert.deepEqual(chartInputIssues({...mapped,y:'open',secondary_y:'open',lower:'open',upper:'open'},{columns}),[]);
 assert.ok(chartInputIssues({...mapped,max_points:20001},{columns}).some(issue=>issue.includes('20,000')));
 assert.ok(chartInputIssues({...mapped,time_unit:'day'},{columns}).some(issue=>issue.includes('without buckets')));
});

test('agreement mapping uses distinct numeric measures with an explicit bounded display',()=>{
 const mapped=chartDefaults({...config,x:'group',y:'value'},'bland_altman',dataset);assert.equal(mapped.x,'value');assert.equal(mapped.y,'other');assert.equal(mapped.point_mode,'sample');assert.equal(mapped.max_points,5000);assert.deepEqual(chartInputIssues(mapped,dataset),[]);
 assert.ok(chartInputIssues({...mapped,y:mapped.x},dataset).some(issue=>issue.includes('distinct numeric measurements')));assert.ok(chartInputIssues({...mapped,max_points:20001},dataset).some(issue=>issue.includes('20,000')));
});

test('bump defaults select continuous periods, one scalar entity and numeric count measure',()=>{
 const dataset={columns:[{name:'when',dtype:'TIMESTAMP',numeric:false},{name:'entity',dtype:'VARCHAR',numeric:false},{name:'amount',dtype:'DOUBLE',numeric:true}]};
 const mapped=chartDefaults({...config,x:'entity',y:'entity',aggregation:'count'},'bump',dataset);assert.equal(mapped.x,'when');assert.equal(mapped.y,'amount');assert.equal(mapped.group,'entity');assert.equal(mapped.time_unit,'day');assert.equal(mapped.rank_order,'high');assert.deepEqual(chartInputIssues(mapped,dataset),[]);
 assert.ok(chartInputIssues({...mapped,x:'entity'},dataset).includes('Rank periods must be numeric or typed time.'));
});

test('ACF defaults use one regular order/measurement and bounded original series settings',()=>{
 const dataset={columns:[{name:'time',dtype:'DATE',numeric:false},{name:'amount',dtype:'DOUBLE',numeric:true}]};const mapped=chartDefaults({...config,x:'bad',y:'bad'},'acf',dataset);assert.equal(mapped.x,'time');assert.equal(mapped.y,'amount');assert.equal(mapped.acf_lags,40);assert.equal(mapped.series_window_rows,100000);assert.equal(mapped.time_unit,'raw');assert.deepEqual(chartInputIssues(mapped,dataset),[]);assert.ok(chartInputIssues({...mapped,acf_lags:1001},dataset).includes('Maximum lag must be a whole number from 1 to 1,000.'));
});

test('leaving invalid ACF controls cannot poison another chart with hidden NaN series fields',()=>{
 const dataset={columns:[{name:'category',dtype:'VARCHAR',numeric:false},{name:'amount',dtype:'DOUBLE',numeric:true}]};const next=chartDefaults({...config,kind:'acf',series_window_rows:NaN,acf_lags:NaN},'bar',dataset);assert.equal(next.series_window_rows,100000);assert.equal(next.acf_lags,40);assert.deepEqual(chartInputIssues(next,dataset),[]);
});

test('Gantt has typed endpoint roles and optional scalar resource; stale roles clear on kind/dataset changes',()=>{
 const dataset={columns:[{name:'start',dtype:'TIMESTAMP',numeric:false},{name:'end',dtype:'TIMESTAMP',numeric:false},{name:'task',dtype:'VARCHAR',numeric:false},{name:'resource',dtype:'VARCHAR',numeric:false},{name:'amount',dtype:'DOUBLE',numeric:true}]};
 const gantt=chartDefaults({...config,x:'start',y:'end',group:'task',resource:'resource'},'gantt',dataset);assert.equal(gantt.y,'end');assert.equal(gantt.resource,'resource');assert.deepEqual(chartInputIssues(gantt,dataset),[]);assert.deepEqual(chartInputIssues({...gantt,y:'start'},dataset),[]);
 const other=chartDefaults(gantt,'bar',dataset);assert.equal(other.resource,'');assert.equal(other.y,'amount');assert.ok(!('resource'in chartComputation({...other,resource:'gone'})));
 const switched=chartDefaults(gantt,'gantt',{columns:dataset.columns.filter(column=>column.name!=='resource')});assert.equal(switched.resource,'');assert.ok(chartInputIssues({...gantt,y:'amount'},dataset).includes('Choose typed start and end time columns.'));
});
test('network activates only native endpoint and optional weight roles, including same-role loops',()=>{
 const dataset={columns:[{name:'node',numeric:false,dtype:'VARCHAR'},{name:'weight',numeric:true,dtype:'DOUBLE'}]},cfg={...config,kind:'network',x:'node',group:'node',y:'',bins:NaN,resource:'gone',lower:'gone',measures:['gone'],time_zone:'invalid'};
 const query=chartComputation(cfg);assert.deepEqual(query,{kind:'network',x:'node',group:'node',y:'',aggregation:'count',cross_filters:config.cross_filters});assert.deepEqual(chartInputIssues(cfg,dataset),[]);assert.equal(changeChartInput(cfg,dataset,'y','weight').aggregation,'sum');assert.equal(chartComputation({...cfg,y:'weight'}).aggregation,'sum');assert.equal(chartComputation({...cfg,metric:{id:'unsupported'}}).metric.id,'unsupported');const defaults=chartDefaults(cfg,'network',dataset);assert.equal(defaults.y,'');assert.equal(defaults.group,'node');assert.equal(defaults.aggregation,'count');
});
test('QQ activates measurement/group/display budget without stale synthetic X or source sampling',()=>{const dataset={columns:[{name:'value',numeric:true,dtype:'DOUBLE'},{name:'category',numeric:false,dtype:'VARCHAR'}]},cfg={...config,kind:'qq',x:'stale',y:'value',group:'category',max_points:20,point_mode:'sample',bins:NaN,time_zone:'invalid',dimensions:['gone']};const query=chartComputation(cfg);assert.equal(query.x,'');assert.equal(query.max_points,20);assert.equal(query.point_mode,undefined);assert.deepEqual(query.cross_filters,config.cross_filters);assert.deepEqual(chartInputIssues(cfg,dataset),[]);const defaults=chartDefaults({...cfg,kind:'bar'},'qq',dataset);assert.equal(defaults.x,'');assert.equal(defaults.y,'value');assert.equal(defaults.max_points,5000);});
test('missingness has no fake axes/numeric measure and preserves a too-wide requested pattern subset for repair',()=>{const dataset={columns:[{name:'a',numeric:false,dtype:'VARCHAR'},{name:'b',numeric:false,dtype:'NULL'},...Array.from({length:7},(_,i)=>({name:'x'+i,numeric:false,dtype:'VARCHAR'}))]},cfg={...config,kind:'missingness',x:'old',y:'old',dimensions:['a','b'],missingness_view:'patterns',bins:NaN,resource:'old'};const defaults=chartDefaults(cfg,'missingness',dataset);assert.equal(defaults.x,'');assert.equal(defaults.y,'');assert.deepEqual(chartInputIssues(cfg,dataset),[]);const query=chartComputation(cfg);assert.deepEqual(query.dimensions,['a','b']);assert.equal(query.bins,undefined);assert.equal(query.x,undefined);const wide={...cfg,dimensions:dataset.columns.map(c=>c.name)};assert.match(chartInputIssues(wide,dataset)[0],/2–8/);assert.deepEqual(chartInputIssues({...wide,missingness_view:'co_missing'},dataset),[]);assert.equal(chartDefaults(wide,'missingness',dataset).dimensions.length,9);});
test('PACF uses its independent lag key and chronological roles, ignoring stale scatter parameters',()=>{const cfg={...config,kind:'pacf',x:'time',y:'value',acf_lags:NaN,pacf_lags:8,bins:NaN,series_scope:'latest',series_window_rows:100,series_grid:'calendar',time_zone:'UTC'},query=chartComputation(cfg);assert.equal(query.pacf_lags,8);assert.equal(query.acf_lags,undefined);assert.equal(query.bins,undefined);assert.equal(query.series_scope,'latest');const dataset={columns:[{name:'time',dtype:'DATE',numeric:false},{name:'value',dtype:'DOUBLE',numeric:true}]};assert.deepEqual(chartInputIssues(cfg,dataset),[]);assert.match(chartInputIssues({...cfg,series_window_rows:2},dataset).join(' '),/3 ordered/);});

test('forest projects only supplied row roles and nullable reference, ignores stale aggregation/time/size state',()=>{const p=chartComputation({...config,kind:'forest',x:'label',y:'estimate',lower:'lo',upper:'hi',forest_reference:0,aggregation:'count',time_unit:'month',size:'unused',dimensions:['old'],max_points:NaN});assert.deepEqual(p,{kind:'forest',x:'label',y:'estimate',lower:'lo',upper:'hi',forest_reference:0,cross_filters:config.cross_filters});assert.equal(chartQueryKey(config),chartQueryKey({...config,forest_reference:1}));const ds={columns:[{name:'label',numeric:false,dtype:'VARCHAR'},{name:'estimate',numeric:true,dtype:'DOUBLE'},{name:'lo',numeric:true,dtype:'DOUBLE'},{name:'hi',numeric:true,dtype:'DOUBLE'}]};assert.deepEqual(chartInputIssues({...config,kind:'forest',x:'label',y:'estimate',lower:'lo',upper:'hi',forest_reference:1},ds),[]);assert.match(chartInputIssues({...config,kind:'forest',x:'label',y:'estimate',lower:'lo',upper:'hi',forest_reference:2},ds).join(),/zero or one/);const next=chartDefaults({...config,kind:'forest',lower:'lo',upper:'hi',forest_reference:0},'forest',ds);assert.equal(next.forest_reference,0);assert.equal(next.lower,'lo');assert.equal(next.upper,'hi');});
test('forest chooses a scalar label default instead of an impossible nested field',()=>{const ds={columns:[{name:'nested',numeric:false,dtype:'LIST(VARCHAR)'},{name:'label',numeric:false,dtype:'VARCHAR'},{name:'estimate',numeric:true,dtype:'DOUBLE'},{name:'lower',numeric:true,dtype:'DOUBLE'},{name:'upper',numeric:true,dtype:'DOUBLE'}]};const next=chartDefaults({...config,x:'nested'},'forest',ds);assert.equal(next.x,'label');assert.deepEqual(chartInputIssues(next,ds),[]);const numeric=chartDefaults({...config,kind:'forest',x:'estimate',y:'estimate',lower:'lower',upper:'upper'},'forest',ds);assert.equal(numeric.x,'estimate');});


test('heatmap rejects over-limit dimensions before submitting a query',()=>{
 const columns=Array.from({length:21},(_,i)=>({name:'n'+i,numeric:true,dtype:'DOUBLE'}));
 const c={...config,kind:'heatmap',dimensions:columns.map(c=>c.name),group:'',size:''};
 assert.ok(chartInputIssues(c,{columns}).some(message=>message.includes('2–20')));
 assert.deepEqual(chartInputIssues({...c,dimensions:c.dimensions.slice(0,20)},{columns}),[]);
});
test('categorical node roles exclude array values and accept enum values',()=>{
 const columns=[{name:'array',numeric:false,dtype:'VARCHAR[]'},{name:'enum',numeric:false,dtype:'ENUM(\"A\",\"B\")'},{name:'label',numeric:false,dtype:'VARCHAR'}];
 assert.ok(chartInputIssues({...config,kind:'network',x:'array',group:'label',y:'',aggregation:'count'},{columns}).length);
 assert.deepEqual(chartInputIssues({...config,kind:'network',x:'enum',group:'label',y:'',aggregation:'count'},{columns}),[]);
});

test('inactive point size cannot block categorical count charts',()=>{assert.deepEqual(chartInputIssues({...config,aggregation:'count',y:'group',size:'group'},dataset),[]);assert.ok(chartInputIssues({...config,kind:'bubble',x:'value',size:'group'},dataset).some(x=>x.includes('size')));});

test('presentation options persist on the canvas without altering chart query or result identity',()=>{
 const styled={...config,presentation:{category_label_angle:45,hide_legend:true,hide_gridlines:true}};
 assert.equal(chartQueryKey(styled),chartQueryKey(config));
 assert.equal(chartResultKey('sales','v1',styled),chartResultKey('sales','v1',config));
 assert.notEqual(chartRenderKey(styled),chartRenderKey(config));
 assert.equal('presentation' in chartComputation(styled),false);
});

test('validation follows replacement schema snapshots and time zone edits',()=>{
 const spec={...config,time_zone:'Asia/Seoul'};
 const dataset={columns:[{name:'group',dtype:'VARCHAR',numeric:false},{name:'value',dtype:'DOUBLE',numeric:true}]};
 assert.deepEqual(chartInputIssues(spec,dataset),[]);
 const changed={...dataset,columns:dataset.columns.map(c=>({...c,dtype:'VARCHAR',numeric:false}))};
 assert.ok(chartInputIssues(spec,changed).includes('Select a numeric Y column.'));
 for(const zone of ['Invalid/Zone','Invalid/Zone','UTC']){
  assert.equal(chartInputIssues({...spec,time_zone:zone},dataset).includes('Use a valid IANA time zone.'),zone!=='UTC');
 }
});
