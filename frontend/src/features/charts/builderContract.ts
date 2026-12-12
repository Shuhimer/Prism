import type {ChartConfig,Dataset,ChartKind} from '../../types';

const chartFilterQuery=(config:ChartConfig)=>Object.fromEntries(['cross_filters','filter_column','filter_op','filter_value','related_filters','relationship_revision'].filter(key=>key in config).map(key=>[key,(config as unknown as Record<string,unknown>)[key]]));

/** Presentation edits reuse computed data; resource is relevant only to task intervals. */
export function chartComputation(config:ChartConfig) {
 if(config.kind==='forest')return {kind:config.kind,x:config.x,y:config.y,lower:config.lower||'',upper:config.upper||'',forest_reference:config.forest_reference??null,...chartFilterQuery(config),...(config.metric?{metric:config.metric}:{})};
 if(config.kind==='pacf')return {kind:config.kind,x:config.x,y:config.y,pacf_lags:config.pacf_lags??40,series_scope:config.series_scope||'auto',series_window_rows:config.series_window_rows??100000,series_grid:config.series_grid||'auto',time_zone:config.time_zone||'UTC',...chartFilterQuery(config),...(config.metric?{metric:config.metric}:{})};
 if(config.kind==='missingness')return {...(config.metric?{metric:config.metric}:{}),kind:config.kind,dimensions:config.dimensions||[],missingness_view:config.missingness_view||'patterns',...chartFilterQuery(config)};
 if(config.kind==='qq')return {kind:config.kind,x:'',y:config.y,group:config.group||'',max_points:config.max_points??5000,...chartFilterQuery(config),...(config.metric?{metric:config.metric}:{})};
 if(config.kind==='network')return {kind:config.kind,x:config.x,group:config.group||'',y:config.y||'',aggregation:config.y?'sum':'count',...chartFilterQuery(config),...(config.metric?{metric:config.metric}:{})};
 const {presentation:_presentation,title:_title,auto_title:_autoTitle,color:_color,resource,forest_reference:_reference,...query}=config;
 return {...query,...(config.kind==='gantt'?{resource:resource||''}:{})};
}
export function chartQueryKey(config:ChartConfig){
 return JSON.stringify(chartComputation(config),(_key,value)=>value&&typeof value==='object'&&!Array.isArray(value)?Object.fromEntries(Object.keys(value).sort().map(key=>[key,value[key]])):value);
}
/** The external heading is independent of the canvas; keep all other settings
 * in the identity so newly added display options cannot leave a stale plot. */
export function chartRenderKey(config:ChartConfig){
 const {title:_title,auto_title:_autoTitle,...settings}=config;
 return JSON.stringify(settings,(_key,value)=>value&&typeof value==='object'&&!Array.isArray(value)?Object.fromEntries(Object.keys(value).sort().map(key=>[key,value[key]])):value);
}
export function chartResultKey(datasetId:string,version:string,config:ChartConfig){
 return JSON.stringify([datasetId,version,chartQueryKey(config)]);
}

export const timeKinds=new Set(['pacf','acf','gantt','bump','candlestick','bullet','waterfall','line','area','bar','horizontal','stacked','scatter','bubble','grouped','percent_stacked','stacked_area','multi_line','combo','matrix_heatmap','density2d','interval','calendar','box','violin']);
export const pointKinds=new Set(['scatter','bubble','density2d']);
export const groupKinds=new Set(['qq','bump','mosaic','ecdf','stacked','grouped','percent_stacked','stacked_area','multi_line','scatter','bubble','matrix_heatmap','sankey','kde','line','area']);
export const multiKinds=new Set(['line','area','grouped','percent_stacked','stacked_area','multi_line','combo']);
export const noX=new Set(['missingness','qq','ecdf','histogram','kde','heatmap','sunburst','parallel','scatter_matrix']);
export const noY=new Set(['missingness','network','gantt','mosaic','heatmap','parallel','scatter_matrix']);
export const distribution=new Set(['qq','ecdf','histogram','box','violin','kde']);
export const scalarCategory=(column:{numeric:boolean;dtype:string})=>!/[\[\]]/.test(column.dtype)&&(column.numeric||/^(VARCHAR|TEXT|STRING|STR|OBJECT|CATEGORY|CHAR|BPCHAR|ENUM|BOOLEAN|BOOL|U?INT|SMALLINT|BIGINT|HUGEINT|FLOAT|DOUBLE|REAL|DECIMAL|NUMERIC|LONG)(?:$|\()/i.test(column.dtype.trim()));
export const temporal=(dtype:string)=>/^(DATE$|TIMESTAMP)/i.test(dtype.trim());
/** Keep sorting controls aligned with the server's effective axis semantics. */
export function chartXAxis(config:ChartConfig,dataset:Dataset|null):'time'|'value'|'category' {
 const column=dataset?.columns.find(column=>column.name===config.x);
 if(timeKinds.has(config.kind)&&temporal(column?.dtype||'')&&config.x_type!=='category')return 'time';
 if(config.x_type==='value'||(!config.x_type||config.x_type==='auto')&&column?.numeric&&['bump','line','area','multi_line','stacked_area','combo','scatter','bubble','density2d','interval'].includes(config.kind))return 'value';
 return 'category';
}
/** Structural eligibility uses cached schema/coverage only. Semantic roles and joint
 * value checks still need an explicit mapping and server validation. */
const countChartKinds=new Set(['bar','horizontal','line','area','stacked','grouped','percent_stacked','stacked_area','multi_line','pie','donut','radar','funnel','treemap','waterfall','pareto','matrix_heatmap','sankey','sunburst','calendar']);

export function chartAvailabilityProfile(dataset:Dataset|null) {
 if(!dataset)return null;
 const profile={total:dataset.columns.length,rows:dataset.rows,columns:0,numeric:0,dates:0,scalar:0,coordinates:0};
 for(const column of dataset.columns){
  if(dataset.rows && !(column.missing<dataset.rows))continue;
  const isDate=temporal(column.dtype);
  profile.columns++;
  if(column.numeric)profile.numeric++;
  if(isDate)profile.dates++;
  if(column.numeric||isDate)profile.coordinates++;
  if(scalarCategory(column))profile.scalar++;
 }
 return profile;
}

export function chartAvailability(kind:ChartKind,dataset:Dataset|null):string[]{
 return chartAvailabilityFromProfile(kind,chartAvailabilityProfile(dataset));
}

export function chartAvailabilityFromProfile(kind:ChartKind,profile:ReturnType<typeof chartAvailabilityProfile>):string[]{
 if(!profile)return [];
 const {total,rows,columns,numeric,dates,scalar,coordinates}=profile;
 if(kind==='missingness')return total>=2?[]:['Select the required number of dimensions.'];
 if(rows===0||!columns)return ['No valid observations for this chart.'];
 if(kind==='network')return scalar?[]:['Choose scalar source and target node columns.'];
 if(kind==='mosaic')return scalar>=2?[]:['Select two distinct category columns.'];
 if(kind==='gantt')return dates&&scalar?[]:['Choose typed start and end time columns.'];
 if(['scatter','bubble','density2d'].includes(kind))return coordinates?[]:['Point X must be numeric or date/time.'];
 if(['parallel','scatter_matrix'].includes(kind))return coordinates>=2?[]:['Select the required number of dimensions.'];
 if(kind==='heatmap')return numeric>=2?[]:['Correlation requires 2–20 numeric columns.'];
 if(['bland_altman','dumbbell'].includes(kind)&&numeric<2)return ['Select two distinct numeric measurements.'];
 if(['pacf','acf'].includes(kind)&&(!numeric||coordinates<2))return ['Series order must be numeric or typed time and distinct from the measurement.'];
 if(['calendar','candlestick'].includes(kind)&&!dates)return ['Select a typed date/time X column.'];
 if(kind==='bump'&&(!numeric||!coordinates||!scalar))return ['Rank periods must be numeric or typed time.'];
 if(kind==='forest'&&!scalar)return ['Choose an existing scalar estimate label column.'];
 if(kind==='sunburst'&&columns<2)return ['Select the required number of dimensions.'];
 if(!countChartKinds.has(kind)&&!numeric)return ['Select a numeric Y column.'];
 return [];
}
/** Exact native role choices; unknown semantic meanings remain a user decision. */
export function chartColumnAllowed(config:ChartConfig,key:string,column:Dataset['columns'][number]):boolean {
 const {kind}=config,name=column.name;
 if(['lower','upper','target','secondary_y','size'].includes(key))return column.numeric;
 if(key==='x'){
  if(['gantt','candlestick','calendar'].includes(kind))return temporal(column.dtype);
  if(['pacf','acf'].includes(kind))return name!==config.y&&(column.numeric||temporal(column.dtype));
  if(kind==='bump'||pointKinds.has(kind))return column.numeric||temporal(column.dtype);
  if(['geo','bland_altman'].includes(kind))return column.numeric;
  if(['forest','network','mosaic'].includes(kind))return scalarCategory(column);
 }
 if(key==='y'){
  if(kind==='gantt')return temporal(column.dtype);
  if(['pacf','acf'].includes(kind)&&name===config.x)return false;
  if(pointKinds.has(kind))return column.numeric||temporal(column.dtype);
  if(!noY.has(kind))return config.aggregation==='count'&&!distribution.has(kind)&&!['forest','pacf','acf','bump','dumbbell','candlestick','bland_altman','interval','bullet','geo'].includes(kind)||column.numeric;
  if(kind==='network')return column.numeric;
 }
 if(['group','resource'].includes(key)&&['qq','network','mosaic','gantt','bump'].includes(kind))return scalarCategory(column)&&(!['mosaic','bump'].includes(kind)||name!==config.x);
 return true;
}
export function chartDefaults(config:ChartConfig,kind:ChartKind,dataset:Dataset|null):ChartConfig {
 const columns=dataset?.columns||[],numeric=columns.filter(column=>column.numeric).map(column=>column.name);
 const categories=columns.filter(column=>!column.numeric&&!temporal(column.dtype)).map(column=>column.name);
 const dates=columns.filter(column=>temporal(column.dtype)).map(column=>column.name);
 const category=categories[0]||columns[0]?.name||'';
 const exists=(name:string|undefined)=>!!name&&columns.some(column=>column.name===name);
 let y=numeric.includes(config.y)||pointKinds.has(kind)&&dates.includes(config.y)?config.y:numeric[0]||'';
 if(kind==='candlestick')y=numeric.includes(config.y)?config.y:numeric.find(name=>/open|시가/i.test(name))||y;
 if(config.aggregation==='count'&&!pointKinds.has(kind)&&!distribution.has(kind)&&!['interval','bullet','geo'].includes(kind)&&exists(config.y))y=config.y;
 if(!y&&pointKinds.has(kind))y=dates.includes(config.y)?config.y:dates[0]||'';
 if(!y&&!pointKinds.has(kind)&&!distribution.has(kind))y=exists(config.y)?config.y:columns[0]?.name||'';
 let x=exists(config.x)?config.x:category;
 if(pointKinds.has(kind)&&!numeric.includes(x)&&!dates.includes(x))x=numeric.find(name=>name!==y)||dates[0]||numeric[0]||'';
 if(['box','violin'].includes(kind)&&!categories.includes(x)&&!dates.includes(x))x=categories[0]||'';
 if(kind==='geo'){x=numeric.find(name=>/lon|lng/i.test(name))||numeric[0]||'';y=numeric.find(name=>/lat/i.test(name))||numeric.find(name=>name!==x)||'';}
 if(kind==='calendar'&&!dates.includes(x))x=dates[0]||'';
 let xType=timeKinds.has(kind)&&x===config.x?config.x_type||'auto':'auto';
 if(pointKinds.has(kind)&&xType==='category'||xType==='time'&&!dates.includes(x)||xType==='value'&&!numeric.includes(x))xType='auto';
 const bucket=kind==='calendar'?'day':timeKinds.has(kind)&&!pointKinds.has(kind)&&dates.includes(x)&&x===config.x&&xType!=='category'?config.time_unit||'raw':'raw';
 const grouped=['stacked','grouped','percent_stacked','stacked_area','multi_line','matrix_heatmap','sankey'].includes(kind);
 const coordinateNames=columns.filter(column=>column.numeric||temporal(column.dtype)).map(column=>column.name);
 if(kind==='forest'){x=columns.some(c=>c.name===config.x&&scalarCategory(c))?config.x:columns.find(c=>!c.numeric&&scalarCategory(c))?.name||columns.find(scalarCategory)?.name||'';y=numeric.includes(config.y)?config.y:numeric.find(name=>/estimate|effect|coef/i.test(name))||numeric[0]||'';xType='auto';}
 if(kind==='missingness'){x='';y='';xType='auto';}
 if(kind==='qq'){x='';y=numeric.includes(config.y)?config.y:numeric[0]||'';xType='auto';}
 if(kind==='ecdf'){x='';xType='auto';}
 if(kind==='dumbbell')xType='auto';
 if(kind==='bland_altman'){x=numeric.includes(config.x)?config.x:numeric[0]||'';y=numeric.includes(config.y)&&config.y!==x?config.y:numeric.find(name=>name!==x)||'';xType='auto';}
 if(kind==='gantt'){x=dates.includes(config.x)?config.x:dates.find(name=>/start|시작/i.test(name))||dates[0]||'';y=dates.includes(config.y)?config.y:dates.find(name=>/end|finish|종료/i.test(name))||dates.find(name=>name!==x)||x;xType='auto';}
 if(kind==='candlestick'){x=dates.includes(config.x)?config.x:dates[0]||'';xType='auto';}
 if(['pacf','acf','bump'].includes(kind)){y=numeric.includes(config.y)?config.y:numeric[0]||'';x=(dates.includes(config.x)||numeric.includes(config.x))&&(!['pacf','acf'].includes(kind)||config.x!==y)?config.x:dates[0]||numeric.find(name=>name!==y)||'';xType='auto';}
 if(kind==='network'){x=columns.find(column=>column.name===config.x&&scalarCategory(column))?.name||columns.find(scalarCategory)?.name||'';y=numeric.includes(config.y)?config.y:'';xType='auto';}
 if(kind==='mosaic'){x=columns.find(column=>column.name===config.x&&scalarCategory(column))?.name||columns.find(scalarCategory)?.name||'';y='';xType='auto';}
 if(noX.has(kind))x='';
 if(noY.has(kind)&&!['network','gantt'].includes(kind))y='';
 const groupEligible=groupKinds.has(kind)&&(!['qq','ecdf'].includes(kind)||kind===config.kind)&&columns.some(column=>column.name===config.group&&chartColumnAllowed({...config,kind,x},'group',column))
  && !(kind==='sankey'&&config.group===x);
 return {...config,kind,x,y,resource:kind==='gantt'&&exists(config.resource)&&scalarCategory(columns.find(column=>column.name===config.resource)!)?config.resource:'',series_scope:['pacf','acf'].includes(kind)&&['pacf','acf'].includes(config.kind)&&['auto','full','latest'].includes(config.series_scope||'')?config.series_scope:'auto',series_window_rows:Number.isInteger(config.series_window_rows)&&config.series_window_rows!>=2&&config.series_window_rows!<=100000?config.series_window_rows:100000,series_grid:['pacf','acf'].includes(kind)&&['pacf','acf'].includes(config.kind)&&['auto','elapsed','calendar'].includes(config.series_grid||'')?config.series_grid:'auto',pacf_lags:Number.isInteger(config.pacf_lags)&&config.pacf_lags!>=1&&config.pacf_lags!<=1000?config.pacf_lags:40,acf_lags:Number.isInteger(config.acf_lags)&&config.acf_lags!>=1&&config.acf_lags!<=1000?config.acf_lags:40,rank_order:config.rank_order==='low'?'low':'high',bins:kind==='ecdf'?(config.kind==='ecdf'&&Number.isInteger(config.bins)&&config.bins>=5&&config.bins<=60?config.bins:60):config.bins,aggregation:kind==='network'?(y?'sum':'count'):kind==='mosaic'?'count':kind==='dumbbell'?'mean':!numeric.length&&!pointKinds.has(kind)&&!distribution.has(kind)?'count':config.aggregation,
  max_points:['qq','candlestick','bland_altman'].includes(kind)?(config.kind===kind&&Number.isInteger(config.max_points)&&config.max_points!>=1&&config.max_points!<=20000?config.max_points:5000):config.max_points!=null&&Number.isInteger(config.max_points)&&config.max_points>=1&&config.max_points<=1e9?config.max_points:undefined,
  bandwidth:config.bandwidth!=null&&Number.isFinite(config.bandwidth)&&config.bandwidth>=0&&config.bandwidth<=1e12?config.bandwidth:0,
  point_mode:kind==='bland_altman'?(config.kind==='bland_altman'?config.point_mode||'sample':'sample'):['scatter','bubble'].includes(kind)&&['scatter','bubble'].includes(config.kind)?config.point_mode||'sample':'sample',
  group:groupEligible?config.group:kind==='network'?(columns.find(column=>column.name===config.group&&scalarCategory(column))?.name||columns.find(column=>column.name!==x&&scalarCategory(column))?.name||x):kind==='gantt'?(columns.find(column=>column.name===config.group&&scalarCategory(column))?.name||columns.find(column=>!temporal(column.dtype)&&scalarCategory(column))?.name||''):kind==='bump'?(columns.find(column=>column.name===config.group&&column.name!==x&&scalarCategory(column))?.name||columns.find(column=>column.name!==x&&!column.numeric&&!temporal(column.dtype))?.name||''):kind==='mosaic'?(columns.find(column=>column.name===config.group&&column.name!==x&&scalarCategory(column))?.name||columns.find(column=>column.name!==x&&scalarCategory(column))?.name||''):grouped?categories.find(name=>name!==x)||'':'',size:'',measures:[],
  forest_reference:kind==='forest'&&config.kind==='forest'?config.forest_reference??null:null,missingness_view:config.missingness_view==='co_missing'?'co_missing':'patterns',dimensions:kind==='missingness'?(config.kind==='missingness'?(config.dimensions||[]).filter(exists):columns.slice(0,Math.min(4,columns.length)).map(column=>column.name)):kind==='sunburst'?categories.slice(0,2):kind==='heatmap'?numeric.slice(0,20):['parallel','scatter_matrix'].includes(kind)?coordinateNames.slice(0,3):[],
  secondary_y:kind==='candlestick'?(config.kind==='candlestick'&&numeric.includes(config.secondary_y||'')?config.secondary_y:numeric.find(name=>/close|종가/i.test(name))||numeric.find(name=>name!==y)||y):kind==='dumbbell'?(numeric.includes(config.secondary_y||'')&&config.secondary_y!==y?config.secondary_y:numeric.find(name=>name!==y)||''):numeric.find(name=>name!==y)||y,
  lower:kind==='forest'&&config.kind==='forest'&&numeric.includes(config.lower||'')?config.lower:['forest','interval','candlestick'].includes(kind)?numeric.find(name=>/lower|low|하한/i.test(name))||'':'',
  upper:kind==='forest'&&config.kind==='forest'&&numeric.includes(config.upper||'')?config.upper:['forest','interval','candlestick'].includes(kind)?numeric.find(name=>/upper|high|상한/i.test(name))||'':'',
  target:kind==='bullet'?numeric.find(name=>/target|goal|목표/i.test(name))||'':'',
  series_mode:['line','area'].includes(kind)&&groupEligible?config.series_mode||'single':'single',x_type:xType,time_unit:['gantt','pacf','acf'].includes(kind)?'raw':kind==='bump'&&dates.includes(x)?(config.kind==='bump'?config.time_unit||'day':'day'):kind==='candlestick'?'raw':bucket,sort_by:'x',sort_desc:false};
}

// Columns are immutable API snapshots; refetching the schema supplies a new array.
const columnIndexes=new WeakMap<Dataset['columns'],Map<string,Dataset['columns'][number]>>();
export function chartColumns(dataset:Dataset){
 let index=columnIndexes.get(dataset.columns);
 if(!index){
  index=new Map(dataset.columns.map(column=>[column.name,column]));
  columnIndexes.set(dataset.columns,index);
 }
 return index;
}

let lastZone='UTC', lastZoneValid=true;
function validTimeZone(zone:string){
 if(zone!==lastZone){
  lastZone=zone;
  try{new Intl.DateTimeFormat('en',{timeZone:zone});lastZoneValid=true;}
  catch{lastZoneValid=false;}
 }
 return lastZoneValid;
}

/** Metadata-only preflight; value-dependent checks remain authoritative on the server. */
export function chartInputIssues(config:ChartConfig,dataset:Dataset|null):string[]{
 if(!dataset)return [];
 const columns=chartColumns(dataset);
 const exists=(name:string|undefined)=>!!name&&columns.has(name);
 const numeric=(name:string|undefined)=>!!name&&!!columns.get(name)?.numeric;
 const time=(name:string|undefined)=>!!name&&temporal(columns.get(name)?.dtype||'');
 const c=config,kind=c.kind,issues:string[]=[];
 const add=(condition:boolean,message:string)=>{if(condition)issues.push(message);};
 if(kind==='forest'){add(!exists(c.x)||!scalarCategory(columns.get(c.x)!), 'Choose an existing scalar estimate label column.');add(!numeric(c.y)||!numeric(c.lower)||!numeric(c.upper),'Choose numeric estimate, lower and upper columns.');add(c.forest_reference!=null&&![0,1].includes(c.forest_reference),'Choose no reference, zero or one.');add(!!c.metric,'Reported intervals require supplied source columns, not a fitted metric.');return issues;}
 if(kind==='missingness'){add(!!c.metric,'Missingness requires original columns, not a saved metric.');const cap=c.missingness_view==='co_missing'?20:8,names=c.dimensions||[];add(names.length<2||names.length>cap||new Set(names).size!==names.length||names.some(name=>!exists(name)),cap===8?'Select 2–8 distinct existing columns for exact NULL patterns.':'Select 2–20 distinct existing columns for co-missing evidence.');return issues;}
 if(kind==='qq'){add(!numeric(c.y),'Select a numeric Y column.');add(!!c.group&&(!exists(c.group)||!scalarCategory(columns.get(c.group)!)),'Select an existing group column.');add(!!c.metric,'Q–Q plots require a supplied numeric measurement.');add(c.max_points!=null&&(!Number.isInteger(c.max_points)||c.max_points<1||c.max_points>20000),'Displayed quantiles must be a whole number from 1 to 20,000.');return issues;}
 if(kind==='network'){add([c.x,c.group].some(name=>!exists(name)||!scalarCategory(columns.get(name)!)),'Choose scalar source and target node columns.');add(!!c.y&&!numeric(c.y),'Edge weight must be numeric.');add(!!c.metric,'Network edges require raw counts or supplied weights.');return issues;}
 add(!noX.has(kind)&&!['box','violin'].includes(kind)&&!exists(c.x),'Select an X column.');
 add(['box','violin'].includes(kind)&&!!c.x&&!exists(c.x),'Select an existing group column.');
 const countable=!['pacf','acf','dumbbell','bump'].includes(kind)&&c.aggregation==='count'&&!pointKinds.has(kind)&&!distribution.has(kind)&&!['interval','bullet','geo'].includes(kind);
 if(!noY.has(kind))add(countable?!exists(c.y):!numeric(c.y)&&!(pointKinds.has(kind)&&time(c.y)),countable?'Select a column to count.':'Select a numeric Y column.');
 add(pointKinds.has(kind)&&exists(c.x)&&!numeric(c.x)&&!time(c.x),'Point X must be numeric or date/time.');
 add(pointKinds.has(kind)&&c.x_type==='category','Point charts require a continuous X axis.');
 add(kind==='gantt'&&(!time(c.x)||!time(c.y)),'Choose typed start and end time columns.');
 add(kind==='gantt'&&(!exists(c.group)||!scalarCategory(columns.get(c.group)!)),'Choose a scalar task label column.');
 add(kind==='gantt'&&!!c.resource&&(!exists(c.resource)||!scalarCategory(columns.get(c.resource)!)),'Resource must be an existing scalar column.');
 add(['pacf','acf'].includes(kind)&&(!numeric(c.x)&&!time(c.x)||c.x===c.y),'Series order must be numeric or typed time and distinct from the measurement.');
 add(['pacf','acf'].includes(kind)&&(!!c.metric||!!c.group||!!c.measures?.length||!!c.dimensions?.length),'Ordered series use one supplied measurement without groups or extra dimensions.');
 add(['pacf','acf','gantt'].includes(kind)&&((c.time_unit||'raw')!=='raw'||c.x_type==='category'),'Ordered source rows require raw continuous coordinates.');
 add(['pacf','acf'].includes(kind)&&c.series_window_rows!=null&&(!Number.isInteger(c.series_window_rows)||c.series_window_rows<2||c.series_window_rows>100000),'Series window rows must be a whole number from 2 to 100,000.');
 add(kind==='pacf'&&c.series_window_rows!=null&&c.series_window_rows<3,'PACF window requires at least 3 ordered observations.');
 add(kind==='pacf'&&c.pacf_lags!=null&&(!Number.isInteger(c.pacf_lags)||c.pacf_lags<1||c.pacf_lags>1000),'Maximum lag must be a whole number from 1 to 1,000.');
 add(kind==='acf'&&c.acf_lags!=null&&(!Number.isInteger(c.acf_lags)||c.acf_lags<1||c.acf_lags>1000),'Maximum lag must be a whole number from 1 to 1,000.');
 add(kind==='bump'&&(!numeric(c.x)&&!time(c.x)||c.x_type==='category'),'Rank periods must be numeric or typed time.');
 add(kind==='bump'&&(!exists(c.group)||c.group===c.x||!scalarCategory(columns.get(c.group)!)),'Select a scalar entity column distinct from periods.');
 add(kind==='bump'&&!!c.metric,'Bump ranking requires a supplied measure aggregation.');
 add(kind==='geo'&&(!numeric(c.x)||!numeric(c.y)),'Select numeric longitude and latitude columns.');
 const grouped=['stacked','grouped','percent_stacked','stacked_area','matrix_heatmap','sankey'].includes(kind);
 add(grouped&&!c.measures?.length&&!exists(c.group),'Select a series group or additional measures.');
 add(kind==='mosaic'&&(!exists(c.group)||c.group===c.x),'Select two distinct category columns.');
 add(kind==='mosaic'&&[c.x,c.group].some(name=>exists(name)&&!scalarCategory(columns.get(name)!)),'Mosaic inputs must be scalar categories.');
 add(kind==='sankey'&&exists(c.x)&&c.x===c.group,'Source and target columns must be different.');
 add(kind==='ecdf'&&(!Number.isInteger(c.bins)||c.bins<5||c.bins>60),'Approximation resolution must be a whole number from 5 to 60.');
 add(!!c.group&&!exists(c.group),'Select an existing group column.');
 add(kind==='bland_altman'&&(!numeric(c.x)||!numeric(c.y)||c.x===c.y),'Select two distinct numeric measurements.');
 add(kind==='bland_altman'&&c.max_points!=null&&(!Number.isInteger(c.max_points)||c.max_points<1||c.max_points>20000),'Displayed agreement points must be a whole number from 1 to 20,000.');
 add(kind==='candlestick'&&(!time(c.x)||!numeric(c.y)||!numeric(c.secondary_y)||!numeric(c.lower)||!numeric(c.upper)),'Select typed time and numeric open, close, low and high columns.');
 add(kind==='candlestick'&&((c.time_unit||'raw')!=='raw'||!['auto','time'].includes(c.x_type||'auto')),'Candlesticks require raw typed time without buckets.');
 add(kind==='candlestick'&&c.max_points!=null&&(!Number.isInteger(c.max_points)||c.max_points<1||c.max_points>20000),'Displayed candles must be a whole number from 1 to 20,000.');
 add(kind==='dumbbell'&&(!numeric(c.secondary_y)||c.secondary_y===c.y),'Select a distinct numeric ending measure.');
 add(kind==='dumbbell'&&c.aggregation!=='mean','Before and after charts use complete-pair means.');
 add(kind==='combo'&&!numeric(c.secondary_y),'Select a numeric secondary measure.');
 add(kind==='interval'&&(!numeric(c.lower)||!numeric(c.upper)),'Select numeric lower and upper bounds.');
 add(kind==='bullet'&&!numeric(c.target),'Select a numeric target measure.');
 add(['scatter','bubble','geo'].includes(kind)&&!!c.size&&!numeric(c.size),'Select a numeric point size column.');
 const dimensions=c.dimensions||[],measures=c.measures||[];
 if(['parallel','scatter_matrix','sunburst'].includes(kind))add(dimensions.length<2||dimensions.length>(kind==='sunburst'?4:kind==='scatter_matrix'?5:8),'Select the required number of dimensions.');
 if(kind==='heatmap')add(dimensions.length>20||dimensions.length===1||!dimensions.length&&dataset.columns.filter(column=>column.numeric).length<2,'Correlation requires 2–20 numeric columns.');
 add(dimensions.some(name=>!exists(name)||kind!=='sunburst'&&!numeric(name)&&!(kind!=='heatmap'&&time(name))),'Check the selected dimension types.');
 add(new Set(dimensions).size!==dimensions.length||new Set(measures).size!==measures.length,'Selected columns must be distinct.');
 add(measures.length>6||measures.some(name=>!numeric(name))||measures.length>0&&!multiKinds.has(kind),'Check the additional numeric measures.');
 add(measures.length>0&&!!c.group,'Choose either a series group or additional measures.');
 add(c.x_type==='time'&&!time(c.x)||kind==='calendar'&&!time(c.x),'Select a typed date/time X column.');
 add(c.x_type==='value'&&!numeric(c.x),'Select a numeric X column.');
 add(!!c.x_type&&c.x_type!=='auto'&&!timeKinds.has(kind)&&!(['forest','mosaic','dumbbell','network'].includes(kind)&&c.x_type==='category')&&!(kind==='bland_altman'&&c.x_type==='value'),'This chart requires automatic X interpretation.');
 add((c.time_unit||'raw')!=='raw'&&(!time(c.x)||!timeKinds.has(kind)||pointKinds.has(kind)||c.x_type==='category'),'Time buckets require a supported aggregate time axis.');
 add(kind==='calendar'&&!['raw','day'].includes(c.time_unit||'raw'),'Calendar charts use daily buckets.');
 add(!!c.filter_column&&!exists(c.filter_column),'Select an existing filter column.');
 add(!!c.filter_column&&!!c.filter_value&&['gt','lt'].includes(c.filter_op)&&(!c.filter_value.trim()||!Number.isFinite(Number(c.filter_value))),'Enter a finite numeric filter value.');
 add(c.max_points!=null&&(!Number.isInteger(c.max_points)||c.max_points<1||c.max_points>1e9),'Point limits must be whole numbers from 1 to 1,000,000,000.');
 add(c.bandwidth!=null&&(!Number.isFinite(c.bandwidth)||c.bandwidth<0||c.bandwidth>1e12),'Bandwidth must be finite and between 0 and 1e12.');
 add(!validTimeZone(c.time_zone??'UTC'),'Use a valid IANA time zone.');
 return [...new Set(issues)];
}

/** Move coordinate-specific display settings with their measured columns. */
function rotatedPresentation(config:ChartConfig):ChartConfig['presentation'] {
 const presentation=config.presentation;
 const limits=presentation?.axis_limits;
 const reference=presentation?.reference_line;
 return presentation?{...presentation,
   ...(limits?{axis_limits:{...(limits.y?{x:limits.y}:{}),...(limits.x?{y:limits.x}:{})}}:{}),
   ...(reference?{reference_line:{...reference,axis:reference.axis==='x'?'y':'x'}}:{})}:presentation;
}
export function swapChartAxes(config:ChartConfig):ChartConfig {
 if(!pointKinds.has(config.kind)||config.metric||!config.x||!config.y||config.x===config.y)return config;
 return {...config,x:config.y,y:config.x,x_type:'auto',time_unit:'raw',...(config.presentation?{presentation:rotatedPresentation(config)}:{})};
}
export function categoryBarShortcuts(config:ChartConfig,dataset:Dataset|null):boolean {
 const column=dataset?.columns.find(column=>column.name===config.x);
 return !!column&&!temporal(column.dtype)&&['bar','horizontal'].includes(config.kind)&&chartXAxis(config,dataset)==='category';
}
export function rankCategoryBars(config:ChartConfig):ChartConfig {
 return {...config,sort_by:'value',sort_desc:!(config.sort_by==='value'&&config.sort_desc)};
}
export function rotateCategoryBars(config:ChartConfig):ChartConfig {
 if(!['bar','horizontal'].includes(config.kind))return config;
 return {...config,kind:config.kind==='bar'?'horizontal':'bar',...(config.presentation?{presentation:rotatedPresentation(config)}:{})};
}

export function changeChartInput<K extends keyof ChartConfig>(config:ChartConfig,dataset:Dataset|null,key:K,value:ChartConfig[K]):ChartConfig {
 const next={...config,[key]:value};
 if(config.kind==='network'&&key==='y')next.aggregation=value?'sum':'count';
 if(key==='point_mode'&&value==='full'&&next.max_points!=null&&(!Number.isInteger(next.max_points)||next.max_points<1||next.max_points>1e9))delete next.max_points;
 if(key==='x'){next.x_type='auto';next.time_unit=config.kind==='calendar'?'day':'raw';if(config.kind==='sankey'&&next.group===value)next.group='';}
 if(key==='y')next.measures=(config.measures||[]).filter(name=>name!==value);
 if(key==='group'&&['line','area'].includes(config.kind)){next.series_mode=value?'group':'single';if(value)next.measures=[];}
 if(key==='aggregation'&&value!=='count'&&!dataset?.columns.some(column=>column.name===config.y&&column.numeric))next.y=dataset?.columns.find(column=>column.numeric)?.name||'';
 if(key==='x_type'&&value==='category')next.time_unit='raw';
 return next;
}
