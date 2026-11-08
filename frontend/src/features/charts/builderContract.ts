import type {ChartConfig,Dataset,ChartKind} from '../../types';

/** Presentation edits reuse computed data; every other parameter remains an input. */
export function chartComputation(config:ChartConfig) {
 const {title:_title,color:_color,...query}=config;
 return query;
}
export function chartQueryKey(config:ChartConfig){
 return JSON.stringify(chartComputation(config),(_key,value)=>value&&typeof value==='object'&&!Array.isArray(value)?Object.fromEntries(Object.keys(value).sort().map(key=>[key,value[key]])):value);
}
export function chartResultKey(datasetId:string,version:string,config:ChartConfig){
 return JSON.stringify([datasetId,version,chartQueryKey(config)]);
}

export const timeKinds=new Set(['bullet','waterfall','line','area','bar','horizontal','stacked','scatter','bubble','grouped','percent_stacked','stacked_area','multi_line','combo','matrix_heatmap','density2d','interval','calendar','box','violin']);
export const pointKinds=new Set(['scatter','bubble','density2d']);
export const multiKinds=new Set(['line','area','grouped','percent_stacked','stacked_area','multi_line','combo']);
export const noX=new Set(['histogram','kde','heatmap','sunburst','parallel','scatter_matrix']);
export const noY=new Set(['heatmap','parallel','scatter_matrix']);
export const distribution=new Set(['histogram','box','violin','kde']);
export const temporal=(dtype:string)=>/^(DATE$|TIMESTAMP)/i.test(dtype.trim());
/** Keep sorting controls aligned with the server's effective axis semantics. */
export function chartXAxis(config:ChartConfig,dataset:Dataset|null):'time'|'value'|'category' {
 const column=dataset?.columns.find(column=>column.name===config.x);
 if(timeKinds.has(config.kind)&&temporal(column?.dtype||'')&&config.x_type!=='category')return 'time';
 if(config.x_type==='value'||(!config.x_type||config.x_type==='auto')&&column?.numeric&&['line','area','multi_line','stacked_area','combo','scatter','bubble','density2d','interval'].includes(config.kind))return 'value';
 return 'category';
}
export function chartDefaults(config:ChartConfig,kind:ChartKind,dataset:Dataset|null):ChartConfig {
 const columns=dataset?.columns||[],numeric=columns.filter(column=>column.numeric).map(column=>column.name);
 const categories=columns.filter(column=>!column.numeric&&!temporal(column.dtype)).map(column=>column.name);
 const dates=columns.filter(column=>temporal(column.dtype)).map(column=>column.name);
 const category=categories[0]||columns[0]?.name||'';
 const exists=(name:string|undefined)=>!!name&&columns.some(column=>column.name===name);
 let y=numeric.includes(config.y)?config.y:numeric[0]||'';
 if(config.aggregation==='count'&&!pointKinds.has(kind)&&!distribution.has(kind)&&!['interval','bullet','geo'].includes(kind)&&exists(config.y))y=config.y;
 if(!y&&pointKinds.has(kind))y=dates.includes(config.y)?config.y:dates[0]||'';
 if(!y&&!pointKinds.has(kind)&&!distribution.has(kind))y=exists(config.y)?config.y:columns[0]?.name||'';
 let x=exists(config.x)?config.x:category;
 if(pointKinds.has(kind)&&!numeric.includes(x)&&!dates.includes(x))x=numeric.find(name=>name!==y)||dates[0]||numeric[0]||'';
 if(['box','violin'].includes(kind)&&!categories.includes(x)&&!dates.includes(x))x=categories[0]||'';
 if(kind==='geo'){x=numeric.find(name=>/lon|lng/i.test(name))||numeric[0]||'';y=numeric.find(name=>/lat/i.test(name))||numeric.find(name=>name!==x)||'';}
 if(kind==='calendar')x=dates[0]||'';
 let xType=timeKinds.has(kind)&&x===config.x?config.x_type||'auto':'auto';
 if(pointKinds.has(kind)&&xType==='category'||xType==='time'&&!dates.includes(x)||xType==='value'&&!numeric.includes(x))xType='auto';
 const bucket=kind==='calendar'?'day':timeKinds.has(kind)&&!pointKinds.has(kind)&&dates.includes(x)&&x===config.x&&xType!=='category'?config.time_unit||'raw':'raw';
 const grouped=['stacked','grouped','percent_stacked','stacked_area','multi_line','matrix_heatmap','sankey'].includes(kind);
 const coordinateNames=columns.filter(column=>column.numeric||temporal(column.dtype)).map(column=>column.name);
 return {...config,kind,x,y,aggregation:!numeric.length&&!pointKinds.has(kind)&&!distribution.has(kind)?'count':config.aggregation,
  max_points:config.max_points!=null&&Number.isInteger(config.max_points)&&config.max_points>=1&&config.max_points<=1e9?config.max_points:undefined,
  bandwidth:config.bandwidth!=null&&Number.isFinite(config.bandwidth)&&config.bandwidth>=0&&config.bandwidth<=1e12?config.bandwidth:0,
  point_mode:['scatter','bubble'].includes(kind)&&['scatter','bubble'].includes(config.kind)?config.point_mode||'sample':'sample',
  group:grouped?categories.find(name=>name!==x)||'':'',size:'',measures:[],
  dimensions:kind==='sunburst'?categories.slice(0,2):kind==='heatmap'?numeric.slice(0,20):['parallel','scatter_matrix'].includes(kind)?coordinateNames.slice(0,3):[],
  secondary_y:numeric.find(name=>name!==y)||y,
  lower:kind==='interval'?numeric.find(name=>/lower|low|하한/i.test(name))||'':'',
  upper:kind==='interval'?numeric.find(name=>/upper|high|상한/i.test(name))||'':'',
  target:kind==='bullet'?numeric.find(name=>/target|goal|목표/i.test(name))||'':'',
  series_mode:'single',x_type:xType,time_unit:bucket,sort_by:'x',sort_desc:false};
}

/** Metadata-only preflight; value-dependent checks remain authoritative on the server. */
export function chartInputIssues(config:ChartConfig,dataset:Dataset|null):string[]{
 if(!dataset)return [];
 const columns=new Map(dataset.columns.map(column=>[column.name,column]));
 const exists=(name:string|undefined)=>!!name&&columns.has(name);
 const numeric=(name:string|undefined)=>!!name&&!!columns.get(name)?.numeric;
 const time=(name:string|undefined)=>!!name&&temporal(columns.get(name)?.dtype||'');
 const c=config,kind=c.kind,issues:string[]=[];
 const add=(condition:boolean,message:string)=>{if(condition)issues.push(message);};
 add(!noX.has(kind)&&!['box','violin'].includes(kind)&&!exists(c.x),'Select an X column.');
 add(['box','violin'].includes(kind)&&!!c.x&&!exists(c.x),'Select an existing group column.');
 const countable=c.aggregation==='count'&&!pointKinds.has(kind)&&!distribution.has(kind)&&!['interval','bullet','geo'].includes(kind);
 if(!noY.has(kind))add(countable?!exists(c.y):!numeric(c.y)&&!(pointKinds.has(kind)&&time(c.y)),countable?'Select a column to count.':'Select a numeric Y column.');
 add(pointKinds.has(kind)&&exists(c.x)&&!numeric(c.x)&&!time(c.x),'Point X must be numeric or date/time.');
 add(pointKinds.has(kind)&&c.x_type==='category','Point charts require a continuous X axis.');
 add(kind==='geo'&&(!numeric(c.x)||!numeric(c.y)),'Select numeric longitude and latitude columns.');
 const grouped=['stacked','grouped','percent_stacked','stacked_area','matrix_heatmap','sankey'].includes(kind);
 add(grouped&&!c.measures?.length&&!exists(c.group),'Select a series group or additional measures.');
 add(kind==='sankey'&&exists(c.x)&&c.x===c.group,'Source and target columns must be different.');
 add(!!c.group&&!exists(c.group),'Select an existing group column.');
 add(kind==='combo'&&!numeric(c.secondary_y),'Select a numeric secondary measure.');
 add(kind==='interval'&&(!numeric(c.lower)||!numeric(c.upper)),'Select numeric lower and upper bounds.');
 add(kind==='bullet'&&!numeric(c.target),'Select a numeric target measure.');
 add(!!c.size&&!numeric(c.size),'Select a numeric point size column.');
 const dimensions=c.dimensions||[],measures=c.measures||[];
 if(['parallel','scatter_matrix','sunburst'].includes(kind))add(dimensions.length<2||dimensions.length>(kind==='sunburst'?4:kind==='scatter_matrix'?5:8),'Select the required number of dimensions.');
 if(kind==='heatmap')add(dimensions.length===1||!dimensions.length&&dataset.columns.filter(column=>column.numeric).length<2,'Correlation needs at least two numeric columns.');
 add(dimensions.some(name=>!exists(name)||kind!=='sunburst'&&!numeric(name)&&!(kind!=='heatmap'&&time(name))),'Check the selected dimension types.');
 add(new Set(dimensions).size!==dimensions.length||new Set(measures).size!==measures.length,'Selected columns must be distinct.');
 add(measures.length>6||measures.some(name=>!numeric(name))||measures.length>0&&!multiKinds.has(kind),'Check the additional numeric measures.');
 add(measures.length>0&&!!c.group,'Choose either a series group or additional measures.');
 add(c.x_type==='time'&&!time(c.x)||kind==='calendar'&&!time(c.x),'Select a typed date/time X column.');
 add(c.x_type==='value'&&!numeric(c.x),'Select a numeric X column.');
 add(!!c.x_type&&c.x_type!=='auto'&&!timeKinds.has(kind),'This chart requires automatic X interpretation.');
 add((c.time_unit||'raw')!=='raw'&&(!time(c.x)||!timeKinds.has(kind)||pointKinds.has(kind)||c.x_type==='category'),'Time buckets require a supported aggregate time axis.');
 add(kind==='calendar'&&!['raw','day'].includes(c.time_unit||'raw'),'Calendar charts use daily buckets.');
 add(!!c.filter_column&&!exists(c.filter_column),'Select an existing filter column.');
 add(!!c.filter_column&&!!c.filter_value&&['gt','lt'].includes(c.filter_op)&&(!c.filter_value.trim()||!Number.isFinite(Number(c.filter_value))),'Enter a finite numeric filter value.');
 add(c.max_points!=null&&(!Number.isInteger(c.max_points)||c.max_points<1||c.max_points>1e9),'Point limits must be whole numbers from 1 to 1,000,000,000.');
 add(c.bandwidth!=null&&(!Number.isFinite(c.bandwidth)||c.bandwidth<0||c.bandwidth>1e12),'Bandwidth must be finite and between 0 and 1e12.');
 try{new Intl.DateTimeFormat('en',{timeZone:c.time_zone??'UTC'});}catch{issues.push('Use a valid IANA time zone.');}
 return [...new Set(issues)];
}

export function changeChartInput<K extends keyof ChartConfig>(config:ChartConfig,dataset:Dataset|null,key:K,value:ChartConfig[K]):ChartConfig {
 const next={...config,[key]:value};
 if(key==='point_mode'&&value==='full'&&next.max_points!=null&&(!Number.isInteger(next.max_points)||next.max_points<1||next.max_points>1e9))delete next.max_points;
 if(key==='x'){next.x_type='auto';next.time_unit=config.kind==='calendar'?'day':'raw';if(config.kind==='sankey'&&next.group===value)next.group='';}
 if(key==='y')next.measures=(config.measures||[]).filter(name=>name!==value);
 if(key==='group'&&['line','area'].includes(config.kind)){next.series_mode=value?'group':'single';if(value)next.measures=[];}
 if(key==='aggregation'&&value!=='count'&&!dataset?.columns.some(column=>column.name===config.y&&column.numeric))next.y=dataset?.columns.find(column=>column.numeric)?.name||'';
 if(key==='x_type'&&value==='category')next.time_unit='raw';
 return next;
}
