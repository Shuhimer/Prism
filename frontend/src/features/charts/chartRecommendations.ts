import type {ChartConfig, ChartKind, Column, Dataset} from '../../types';

export type ChartRecommendation = {
  config: ChartConfig;
  suggested: Partial<ChartConfig>;
  missingRoles: string[];
  notes: string[];
  confidence: 'metadata' | 'needs-confirmation' | 'unavailable';
};
const temporal = (c: Column) => /^(DATE$|TIMESTAMP)/i.test(c.dtype.trim());
const scalar = (c: Column) => !/[\[\]]|STRUCT|MAP|JSON|LIST|ARRAY|UNION/i.test(c.dtype) &&
  (c.numeric || temporal(c) || /^(VARCHAR|TEXT|STRING|STR|CATEGORY|CHAR|BPCHAR|ENUM|BOOLEAN|BOOL)(?:$|\()/i.test(c.dtype.trim()));
const numeric = (c: Column) => c.numeric && scalar(c);
const coordinate = (c: Column) => numeric(c) || temporal(c);
const category = (c: Column) => scalar(c) && !numeric(c) && !temporal(c);
const multiKinds = new Set<ChartKind>(['line','area','grouped','percent_stacked','stacked_area','multi_line','combo']);
const groupedKinds = new Set<ChartKind>(['stacked','grouped','percent_stacked','stacked_area','multi_line','matrix_heatmap']);
const timeKinds = new Set<ChartKind>(['bar','horizontal','line','area','stacked','grouped','percent_stacked','stacked_area','multi_line','combo','matrix_heatmap','waterfall','interval','bullet','box','violin']);
const countKinds = new Set<ChartKind>(['bar','horizontal','line','area','stacked','grouped','percent_stacked','stacked_area','multi_line','pie','donut','radar','funnel','treemap','waterfall','pareto','matrix_heatmap','sankey','sunburst','calendar']);

export function rankChartColumns(dataset:Dataset){
  const summary = new Map((dataset.summary||[]).map(s=>[s.column,s]));
  const rows = dataset.rows;
  const available = dataset.columns.filter(c=>!/^_+prism_row_id$/.test(c.name)&&c.name!=='analysis_status'&&
    (rows !== 0) && !(rows>0&&c.missing>=rows) && summary.get(c.name)?.count!==0);
  const variation = (c: Column) => {
    const s=summary.get(c.name);
    return c.unique===1 || s?.std===0 || (s?.min!=null&&s?.max!=null&&s.min===s.max) ? 0 : c.unique>1 || (s?.std!=null&&s.std>0) ? 2 : 1;
  };
  const categoryPenalty=(c:Column)=>category(c)&&c.unique>30?1:0;
  const ranked = available.map((c,index)=>({c,index,variation:variation(c),penalty:categoryPenalty(c),
    valid:summary.get(c.name)?.count??Math.max(0,rows-(c.missing||0))})).sort((a,b)=>
      b.variation-a.variation||a.penalty-b.penalty||b.valid-a.valid||a.index-b.index).map(({c})=>c);
  const byName=new Map(available.map(c=>[c.name,c]));
  return {ranked,byName};
}

/** Metadata compatibility is not predictive importance or evidence of business semantics.
 * Every column participates in ranking; source position breaks otherwise equal scores.
 * No value scans, preview inference, name heuristics, or pairwise-bound inference occur.
 */
export function recommendChartColumns(original: ChartConfig, dataset: Dataset, options: {remapGeneric?: boolean; ranking?:ReturnType<typeof rankChartColumns>} = {}): ChartRecommendation {
  const config: ChartConfig = {...original, measures:[...(original.measures||[])], dimensions:[...(original.dimensions||[])]};
  // Explicit auto-configuration may replace generic axes. Semantic roles remain supplied
  // mappings: neither this option nor metadata can establish their business meaning.
  const semanticAxes = new Set<ChartKind>(['forest','geo','candlestick','gantt','dumbbell','bland_altman','bump','network','sankey','mosaic','acf','pacf']);
  if(options.remapGeneric&&!semanticAxes.has(config.kind)){config.x='';config.y='';}
  const missingRoles: string[] = [], notes: string[] = [
    'Suggestions use persisted type, coverage, distinct-count and variation metadata across all columns; varying and compact category columns are preferred, and ties retain source order. They do not measure predictive importance. Validate roles and joint values before use.'
  ];
  const rows=dataset.rows;
  const {ranked,byName}=options.ranking??rankChartColumns(dataset);
  const valid=(name:string|undefined,predicate:(c:Column)=>boolean)=>!!name&&!!byName.get(name)&&predicate(byName.get(name)!);
  const pool=(predicate:(c:Column)=>boolean,except:string[]=[])=>ranked.filter(c=>predicate(c)&&!except.includes(c.name));
  let unavailable=false;
  const missing=(role:string,technical=false)=>{missingRoles.push(role);if(technical)unavailable=true;};
  type Role='x'|'y'|'group'|'size'|'secondary_y'|'lower'|'upper'|'target'|'resource';
  const choose=(role:Role,predicate:(c:Column)=>boolean,except:string[]=[],required=true,preferred?:(c:Column)=>boolean)=>{
    if(!valid(config[role],predicate)||except.includes(config[role]||'')){
      const eligible=(column:Column)=>predicate(column)&&!except.includes(column.name);
      const firstChoice=preferred?ranked.find(column=>eligible(column)&&preferred(column)):undefined;
      config[role]=(firstChoice??ranked.find(eligible))?.name??'';
    }
    if(required&&!config[role])missing(role,true);
  };
  const semantic=(role:Role,predicate:(c:Column)=>boolean,label:string,except:string[]=[])=>{
    if(!valid(config[role],predicate)||except.includes(config[role]||'')){config[role]='';missing(label,!pool(predicate,except).length);}
  };
  const dimensions=(predicate:(c:Column)=>boolean,cap:number,allColumns=false,preferred?:(c:Column)=>boolean)=>{
    const missingnessScore=(c:Column)=>c.missing>0&&c.missing<rows?2:c.missing>0?1:0;
    const candidates=allColumns?dataset.columns.map((c,index)=>({c,index})).sort((a,b)=>missingnessScore(b.c)-missingnessScore(a.c)||(b.c.missing||0)-(a.c.missing||0)||a.index-b.index).map(({c})=>c):ranked;
    const names=new Set(candidates.filter(predicate).map(c=>c.name));
    const retained=[...new Set(config.dimensions)].filter(name=>names.has(name));
    config.dimensions=(retained.length>=2?retained:[...retained,...candidates.filter(c=>predicate(c)&&!retained.includes(c.name)).sort((a,b)=>preferred?Number(preferred(b))-Number(preferred(a)):0).map(c=>c.name)]).slice(0,cap);
    if(config.dimensions.length<2)missing('at least two compatible dimensions',true);
  };
  const label=(role:Role,except:string[]=[])=>{
    if(valid(config[role],c=>scalar(c)&&!temporal(c))&&!except.includes(config[role]||''))return;
    choose(role,category,except);
  };
  const {kind}=config;
  if(kind==='missingness'){
    // NULL patterns deliberately include empty and nested columns. Missingness is their subject.
    dimensions(()=>true,config.missingness_view==='co_missing'?20:8,true);config.x='';config.y='';config.group='';
  } else if(['heatmap','parallel','scatter_matrix','sunburst'].includes(kind)){
    dimensions(kind==='heatmap'?numeric:kind==='sunburst'?scalar:coordinate,kind==='heatmap'?20:kind==='parallel'?8:kind==='scatter_matrix'?5:4,false,kind==='sunburst'?category:undefined);
    config.x='';config.y='';config.group='';
    if(kind==='sunburst'){
      if(pool(numeric).length)choose('y',numeric);else {config.aggregation='count';choose('y',scalar);}
      notes.push('Confirm hierarchy order; column metadata does not establish parent-child relationships.');missing('confirm hierarchy order');
    }
  } else if(['histogram','kde','ecdf','qq','box','violin'].includes(kind)){
    choose('y',numeric);if(['box','violin'].includes(kind))choose('x',c=>category(c)||temporal(c),[],false);else config.x='';
    if(config.group&&!valid(config.group,scalar))config.group='';
  } else if(['scatter','bubble','density2d'].includes(kind)){
    choose('x',coordinate,valid(config.y,coordinate)&&pool(coordinate).length>1?[config.y]:[]);choose('y',coordinate,pool(coordinate).length>1?[config.x]:[]);
    if(kind==='bubble')choose('size',numeric,[],false);
    if(config.x_type==='category')config.x_type='auto';
  } else if(['acf','pacf'].includes(kind)){
    choose('y',numeric,valid(config.x,coordinate)?[config.x]:[]);choose('x',coordinate,[config.y],true,temporal);
    config.group='';config.measures=[];config.dimensions=[];config.time_unit='raw';config.x_type='auto';
    notes.push('Order uniqueness, regular spacing and usable measurement pairs require server validation.');
  } else if(kind==='gantt'){
    semantic('x',temporal,'start time');semantic('y',temporal,'end time');label('group');
    if(config.resource&&!valid(config.resource,scalar))config.resource='';
    config.time_unit='raw';config.x_type='auto';notes.push('Confirm task labels and start/end meaning; typed timestamps do not identify interval direction.');
  } else if(kind==='candlestick'){
    choose('x',temporal);semantic('y',numeric,'open');semantic('secondary_y',numeric,'close');semantic('lower',numeric,'low');semantic('upper',numeric,'high');
    config.time_unit='raw';config.x_type='auto';
  } else if(kind==='geo'){
    semantic('x',numeric,'longitude');semantic('y',numeric,'latitude');notes.push('Numeric ranges cannot establish geographic coordinate semantics.');
  } else if(kind==='forest'){
    label('x');semantic('y',numeric,'estimate');semantic('lower',numeric,'lower bound');semantic('upper',numeric,'upper bound');
    notes.push('Confirm estimate labels, units and supplied interval semantics.');
  } else if(kind==='network'||kind==='sankey'||kind==='mosaic'){
    choose('x',scalar);choose('group',scalar,[config.x]);
    if(kind==='network'){if(!valid(config.y,numeric))config.y='';config.aggregation=config.y?'sum':'count';}
    else if(kind==='mosaic'){config.y='';config.aggregation='count';}
    else if(pool(numeric).length)choose('y',numeric);else {config.aggregation='count';choose('y',scalar);}
    if(kind!=='mosaic'){missing('confirm source and target direction');notes.push('Compatible node columns do not establish relationship direction.');}
  } else if(kind==='bland_altman'){
    choose('x',numeric,valid(config.y,numeric)?[config.y]:[]);choose('y',numeric,[config.x]);missing('confirm paired measurements and common units');
  } else if(kind==='bump'){
    choose('y',numeric);choose('x',coordinate,[config.y]);label('group',[config.x]);missing('confirm period and entity meaning');
  } else {
    choose('x',kind==='calendar'?temporal:c=>category(c)||(timeKinds.has(kind)&&temporal(c))||numeric(c),[],true,category);
    if(countKinds.has(kind)&&!pool(numeric).length){config.aggregation='count';choose('y',scalar);}
    else choose('y',numeric);
    if(groupedKinds.has(kind)&&!config.measures?.length)choose('group',category,[config.x],!multiKinds.has(kind));
    if(kind==='interval'){semantic('lower',numeric,'lower bound');semantic('upper',numeric,'upper bound');}
    if(kind==='bullet')semantic('target',numeric,'target');
    if(kind==='dumbbell'){semantic('secondary_y',numeric,'ending measure',[config.y]);config.aggregation='mean';missing('confirm before and after measurement meaning');}
    if(kind==='combo')choose('secondary_y',numeric,[config.y]);
    if(kind==='calendar')config.time_unit='day';
  }
  const semanticConfirmation:Partial<Record<ChartKind,string>>={
    forest:'confirm estimate labels and interval semantics',geo:'confirm longitude and latitude semantics',
    interval:'confirm lower and upper bound semantics',bullet:'confirm target semantics',
    candlestick:'confirm open, close, low and high semantics',gantt:'confirm start, end and task label semantics'
  };
  if(semanticConfirmation[kind])missing(semanticConfirmation[kind]!);
  // Preserve compatible optional user mappings; never invent business labels from numbers.
  if(config.group&&!valid(config.group,scalar))config.group='';
  if(config.size&&!valid(config.size,numeric))config.size='';
  if(multiKinds.has(kind)){
    config.measures=[...new Set(config.measures)].filter(name=>valid(name,numeric)&&name!==config.y).slice(0,6);
    if(!config.group&&!config.measures.length&&['grouped','percent_stacked','stacked_area','multi_line'].includes(kind))config.measures=pool(numeric,[config.y]).slice(0,6).map(c=>c.name);
    if(config.group)config.measures=[];
    if(groupedKinds.has(kind)&&!config.group&&!config.measures.length)missing('series group or additional measures',true);
  }
  if(config.x_type==='time'&&!valid(config.x,temporal)||config.x_type==='value'&&!valid(config.x,numeric))config.x_type='auto';
  const suggested=Object.fromEntries(Object.entries(config).filter(([key,value])=>{
    const previous=original[key as keyof ChartConfig];
    if(['measures','dimensions'].includes(key)&&Array.isArray(value)&&value.length===0&&previous==null)return false;
    return JSON.stringify(value)!==JSON.stringify(previous);
  })) as Partial<ChartConfig>;
  return {config,suggested,missingRoles:[...new Set(missingRoles)],notes,confidence:unavailable?'unavailable':missingRoles.length?'needs-confirmation':'metadata'};
}
