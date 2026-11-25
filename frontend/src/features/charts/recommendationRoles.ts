import type {ChartConfig} from '../../types';
import {noX,noY,distribution,pointKinds,multiKinds} from './builderContract';

/** Project the chart inputs from the complete proposed configuration. */
export function recommendationRoles(config:ChartConfig, guide:{x?:string;y?:string}) {
 const kind=config.kind, roles:{key:keyof ChartConfig;label:string}[]=[];
 const add=(key:keyof ChartConfig,label:string)=>roles.push({key,label});
 const aggregate=!pointKinds.has(kind)&&!distribution.has(kind)&&!noY.has(kind)&&!['forest','gantt','pacf','acf','geo','dumbbell','candlestick','bland_altman'].includes(kind);
 if(!noX.has(kind))add('x',guide.x||({forest:'Estimate label',gantt:'Start time',pacf:'Order column',acf:'Order column',bump:'Period column',bland_altman:'First measurement (A)',candlestick:'Candle time',mosaic:'First category',dumbbell:'Category',geo:'Longitude',network:'Source node',sankey:'Source node'} as Record<string,string>)[kind]||'X · category, numeric or time');
 if(!noY.has(kind))add('y',(aggregate&&config.aggregation==='count'?'Counted column':guide.y||({forest:'Supplied estimate',pacf:'Measured column (numeric)',acf:'Measured column (numeric)',bump:'Ranked measure',bland_altman:'Second measurement (B)',candlestick:'Open price',dumbbell:'Starting measure (A)',geo:'Latitude'} as Record<string,string>)[kind]||'Y · measure / coordinate'));
 if(['qq','bump','mosaic','ecdf','stacked','grouped','percent_stacked','stacked_area','multi_line','scatter','bubble','matrix_heatmap','sankey','kde','line','area'].includes(kind)&&!config.measures?.length)add('group',kind==='bump'?'Entity column':kind==='mosaic'?'Second category':kind==='sankey'?'Target node':kind==='matrix_heatmap'?'Matrix row':['qq','ecdf'].includes(kind)?'Comparison group (optional)':'Series group');
 if(kind==='network'||kind==='gantt'){add('group',kind==='network'?'Target node':'Task label');add('y',kind==='network'?'Edge weight (optional)':'End time');}
 if(kind==='gantt')add('resource','Resource column (optional)');
 if(multiKinds.has(kind)&&!config.metric)add('measures','Additional measures');
 if(['missingness','heatmap','parallel','scatter_matrix','sunburst'].includes(kind))add('dimensions',kind==='missingness'?'Columns to audit':kind==='sunburst'?'Hierarchy levels (selection order)':'Dimensions');
 if(['forest','interval','candlestick'].includes(kind)){add('lower',kind==='forest'?'Supplied lower bound':kind==='candlestick'?'Low price':'Lower bound');add('upper',kind==='forest'?'Supplied upper bound':kind==='candlestick'?'High price':'Upper bound');}
 if(['combo','dumbbell','candlestick'].includes(kind))add('secondary_y',kind==='dumbbell'?'Ending measure (B)':kind==='candlestick'?'Close price':'Secondary Y (right axis)');
 if(kind==='bullet')add('target','Target measure');
 if(['bubble','geo'].includes(kind))add('size','Point size');
 if(aggregate)add('aggregation','집계 방식');
 return roles;
}
export function recommendationHasChanges(suggested:Partial<ChartConfig>,roles:ReturnType<typeof recommendationRoles>) {
 const mappingKeys=['x','y','group','resource','size','secondary_y','lower','upper','target','dimensions','measures'];
 return Object.keys(suggested).some(key=>!mappingKeys.includes(key)||roles.some(role=>role.key===key));
}

/** Hide empty optional inputs while retaining missing required roles for review. */
export function visibleRecommendationRoles(config:ChartConfig, roles:ReturnType<typeof recommendationRoles>) {
 return roles.filter(({key})=>{
  const value=config[key];
  if(Array.isArray(value)?value.length:!!value)return true;
  if(['measures','size','resource'].includes(key))return false;
  if(key==='x'&&['box','violin'].includes(config.kind))return false;
  if(key==='y'&&config.kind==='network')return false;
  if(key==='group'&&!['bump','mosaic','sankey','matrix_heatmap','network','gantt','stacked'].includes(config.kind))return false;
  return true;
 });
}
